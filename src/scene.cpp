#include "options.h"
#include "scene.h"
#include "fleet.h"
#include "stage.h"
#include "shutter.h"
#include "upscale.h"
#include "crowd.h"
#include "wake.h"
#include "cockpit_motion.h"
namespace coast {
bool Scene::footRoom(V pos, const Farm* damage) const {
    // A broken section of the perimeter still leaves a recessed basin.
    for (auto& [group, id] : road.world.pools) {
        const auto& basin = road.world.objects[id];
        V d = pos - basin.centre;
        if (abs(d.y) < 1.8 && hypot(d.x, d.z) < basin.half.x + 1.12)
            return false;
    }
    auto cell = road.world.cells.find(road.world.key(pos.x, pos.z));
    if (cell == road.world.cells.end())
        return true;
    for (int id : cell->second) {
        const auto& o = road.world.objects[id];
        V d = pos - o.centre;
        if (d.y + .1 > o.half.y || d.y + 1.64 < -o.half.y || abs(d.x * o.cosine - d.z * o.sine) > o.half.x + .3 ||
            abs(d.x * o.sine + d.z * o.cosine) > o.half.z + .3)
            continue;
        if (damage) {
            auto state = damage->impacts.find(id);
            if (state != damage->impacts.end() && state->second.broken())
                continue;
        }
        return false;
    }
    return true;
}
// Depth from one at the lens to zero far off, see inFront in gpu.h.
static M turned(M p) {
    for (int c = 0; c < 4; ++c) p[c][2] = p[c][3] - p[c][2];
    return p;
}
Scene::Scene(Renderer& renderer, const Road& r, const Assets& a, unique_ptr<Fleet> cars) : gpu(renderer), road(r), assets(a), sky(a), fleet(move(cars)) {
    // Seed the high cloud layer. Wind, the moving low volume and light use live time.
    sky.update(gpu, {}, Car{}, V(0), 0, false);
    auto& db = a.db;
    wild = make_unique<Wild>(gpu, a, road.world.wild);
    gpu.loading(.87);
    fleet->connect(gpu, *wild);
    gpu.loading(.90);
    crowd = make_unique<Crowd>(gpu, *wild);
    written.resize(gpu.params.size());
    displaced.resize(gpu.buffers.size());
    nodes.resize(1);
    for (auto& [id, v] : db["nodes"].items()) {
        int i = stoi(id);
        if (i >= nodes.size())
            nodes.resize(i + 1);
        auto& n = nodes[i];
        n.name = v["name"];
        n.m = matrix(v["matrix"]);
        if (v.contains("bounds")) {
            auto& b = v["bounds"];
            n.center = vec(b);
            n.radius = b[3];
            n.reach = b[4].is_number() ? b[4].get<double>() : 0;
        }
    }
    sunCam = matrix(db["sun"]);
    sunProj = matrix(db["sunProj"]);
    cubeProj = turned(matrix(db["cube"][0][1]));
    for (int i = 0; i < 6; i++)
        cube[i] = matrix(db["cube"][i][0]);
    settle();
    for (auto& [name, id] : db["buffers"].items()) {
        auto& buf = db["resources"][id.get<int>()];
        int n = buf["size"].get<int>() / 16;
        auto& stream = streams[name];
        stream.resize(n);
        memcpy(stream.data(), a.data<char>(buf["data"]), 16 * n);
    }
    // The scene, reflection and shadow draws use the same instance streams.
    // Bind them once, then only upload and draw populated slots.
    for (int i = 0; i < Farm::Count; i++) {
        string prefix = string("farm.") + Farm::names[i] + ".farm_";
        for (auto suffix : {"pos", "q", "size"})
            farmStreams.emplace(prefix + suffix, i);
        int positions = db.at("buffers").at(prefix + "pos");
        for (auto& pass : gpu.passes)
            for (auto& draw : pass.draws)
                if (find(draw.vertices.begin(), draw.vertices.end(), positions) != draw.vertices.end())
                    farmDraws[i].push_back(&draw);
        if (farmDraws[i].empty())
            throw runtime_error("Missing farm draw: " + prefix);
    }
    volScale = db["volScale"];
    born.resize(streams.at("dust.aAt").size(), -1);
    int particleBuffer = db.at("buffers").at("dust.aAt");
    for (auto& pass : gpu.passes)
        for (auto& d : pass.draws)
            if (find(d.vertices.begin(), d.vertices.end(), particleBuffer) != d.vertices.end())
                dustDraws.push_back(&d);
    if (dustDraws.empty() || born.size() != 404 + maxMarks + 320 + 6144)
        throw runtime_error("Invalid precipitation buffers");
}
void Scene::animate(const Frame& f, const Traffic& traffic, int viewer) {
    const auto& c = f.car;
    double spin = c.coupled ? c.wheelAngle[2] : c.dist / .348, sweep = abs(c.v / .348) * f.shutter / 60;
    static const array<glm::vec3, 6> palette = {{{.235f, .011f, .012f},
                                                 {.009f, .076f, .34f},
                                                 {.009f, .17f, .105f},
                                                 {.58f, .28f, .008f},
                                                 {.57f, .56f, .52f},
                                                 {.018f, .023f, .029f}}};
    set("car.paint", palette[f.live ? f.paint : 0]);
    glm::vec4 soil(0), water(0), sand(0);
    if (f.live)
        for (int i = 0; i < 4; ++i) {
            soil[i] = float(c.patch[i].deposit);
            water[i] = float(c.patch[i].wetPaint);
            sand[i] = float(c.patch[i].sandShare);
        }
    set("car.soil", soil);
    set("car.spray", water);
    set("car.sand", sand);
    if (f.live && f.sferza && f.paint == 2)
        set("car.paint", glm::vec3(.01, .105, .105));
    set("car.turn", fmod(-spin, 2 * pi));
    set("car.sweep", min(sweep, 2.6));
    models["car.0"] = models["car.1"] = {c.body * trans(0, -.022, 0)};
    M inv = inverse(c.frame) * c.body;
    for (int i = 0; i < 4; i++) {
        bool front = i < 2;
        double side = i % 2 ? 1 : -1, x = front ? 1.36 : -1.29, z = side * (front ? .812 : .8),
               r = front ? .342 : .356;
        double bodyY = inv[0].y * x + inv[2].y * z + inv[3].y, steer = -c.roadWheel(i);
        M still = c.frame *
                  trans(x, r - c.deflection[i] + (c.ride.active ? c.ride.travel[i] : clip(bodyY, -.05, .05) * .12),
                        z + side * .012) *
                  ry(steer) * rx(side * (-.022 + bodyY * .3));
        double turn = c.rotation(i, .348);
        tyrePatch(i, turn, side > 0, r, c.deflection[i]);
        double wheelSweep =
            f.live ? abs(c.drive[i].speed / (c.coupled ? Gearbox::radius() : .348)) * f.shutter / 60 : sweep;
        M flip = ry(side > 0 ? pi : 0), hub = still * rz(-turn) * flip;
        auto key = [&](int j) { return "car." + to_string(2 + 4 * i + j); };
        models[key(0)] = {hub};
        models[key(1)] = {hub, wheelSweep <= .035};
        models[key(2)] = {glm::scale(still, V(1, 1, side > 0 ? -1 : 1))};
        models[key(3)] = {still * flip, wheelSweep > .035};
    }
    sferza(f);
    for (int i = 0; i < traffic.cars.size(); i++) {
        auto& o = traffic.cars[i];
        if (o.racer) continue;
        string name = "traffic." + to_string(i) + ".";
        set("near." + to_string(i), clip(1.25 - length(V(o.m[3]) - c.pos) / 22, .12, 1));
        double blink = o.lane.signal && fmod(o.lane.warning,.72)<.37 ? o.lane.signal*2. : 0.;
        double night = smooth(.16,-.14,cos(f.clock.arc()));
        double rain = f.clock.field.active ? f.clock.field.at(o.m[3].x,o.m[3].z)[0] : f.clock.rain;
        double lamps = max({night, road.tunnel(o.s,12.), .71*f.clock.fog(), .86*rain});
        set("trafficLights." + to_string(i), f.live
            ? glm::vec4(1.2+10.*lamps,.45+1.65*lamps+15.*o.lane.brake,smooth(8.,32.,abs(o.speed)),blink)
            : glm::vec4(1.5,.8,0.,0.));
        for (int j = 0; j < 6; j++) {
            M m = o.m;
            if (j >= 1 && j <= (o.kind == 2 ? 2 : 4)) {
                double r = o.kind == 2 ? .215 : o.kind ? .31 : .272;
                double x = o.kind == 2 ? (j == 1 ? .5 : -.6)
                           : o.kind    ? (j < 3 ? 1.36 : -1.22)
                                       : (j < 3 ? 1.05 : -1.);
                double z = o.kind == 2 ? 0 : (j % 2 ? 1 : -1) * (o.kind ? .76 : .645);
                m *= trans(x, r, z) * ry(z > 0 ? pi : 0) * rz((z > 0 ? 1 : -1) * o.dist / r);
            }
            models[name + to_string(j)] = {m, o.visible};
        }
    }
    M sky = glm::scale(M(1), V(15600));
    sky[3] = glm::dvec4(f.pose.pos, 1);
    models["sky"] = {sky};
    damage(traffic.farm, f.live);
    life(f, traffic);
    dust(f, traffic, viewer);
    for (auto d : dustDraws)
        d->args[1] = uint32_t(activeDust);
    V focus = f.photo ? f.pose.pos : f.car.pos + V(0, .85, 0);
    auto counts = traffic.farm.draw(streams, f.live, f.pose.pos, focus);
    for (int i = 0; i < Farm::Count; i++)
        for (auto d : farmDraws[i])
            d->args[1] = counts[i];
    for (auto& [key, v] : streams) {
        auto found = farmStreams.find(key);
        size_t count = found != farmStreams.end() ? counts[found->second] : v.size();
        if (key.starts_with("dust."))
            count = activeDust;
        if (key == "dust.aPrint")
            count = printSlots;
        if (!count)
            continue;
        int index = assets.db["buffers"][key];
        gpu.queue.WriteBuffer(gpu.buffers[index], 0, v.data(), 16 * count);
    }
}
static M view(const Pose& p) {
    return rz(-p.roll * pi / 180.) * glm::lookAt(p.pos, p.look, V(0, 1, 0));
}
static M projection(const Pose& p, double shape, bool half) {
    return turned(glm::perspective(lensOf(p.fov, shape, half) * pi / 180., half ? 2. * shape : shape, .12, 60000.));
}
static double halton(int n, int base) {
    double x = 0, w = 1;
    while (n) {
        w /= base;
        x += w * (n % base);
        n /= base;
    }
    return x;
}
// District batches store each prop's triangles in one contiguous range.
// Bind just that range under the car's moving sun camera. A prop may be
// well outside the bounds of its original district after being pushed.
static Draw shadowPart(const Road::Landscape::Object& o, const Assets& assets, const vector<Pass>& passes,
                       const Draw& sun) {
    if (sun.groups.empty() || sun.uniforms.empty())
        return {};
    auto district = find_if(passes.begin(), passes.end(), [](const Pass& p) { return p.stage == "district0"; });
    if (district == passes.end())
        return {};
    for (const auto& draw : district->draws) {
        if (o.wheels && draw.vertices.size() == 3 && draw.vertices.back() == o.wheelBuffer &&
            draw.groups.size() == 2 && draw.index && draw.args[1] > 2u * o.first) {
            // Only the released front wheel leaves the parked scooter.
            Draw part = draw;
            part.object = 0;
            part.args[1] = 1;
            part.args[4] = 2u * o.first;
            part.groups[0] = sun.groups.front();
            part.uniforms = {sun.uniforms.front()};
            return part;
        }
        if (draw.vertices.size() != 1 || draw.vertices[0] != o.buffer || !draw.index ||
            draw.groups.size() != 2 || draw.args[3] != 0)
            continue;
        const auto& data = assets.db.at("resources").at(draw.index).at("data");
        auto range = [&](auto* indices) -> Draw {
            auto first = indices + draw.args[2], last = first + draw.args[0];
            auto begin = lower_bound(first, last, uint32_t(o.first));
            auto end = lower_bound(begin, last, uint32_t(o.first + o.count));
            if (begin == end || (begin - first) % 3 || (end - begin) % 3)
                return {};
            Draw part = draw;
            part.object = 0;
            part.args[0] = uint32_t(end - begin);
            part.args[2] = uint32_t(begin - indices);
            part.groups[0] = sun.groups.front();
            part.uniforms = {sun.uniforms.front()};
            return part;
        };
        return draw.shortIndex ? range(assets.data<uint16_t>(data)) : range(assets.data<uint32_t>(data));
    }
    return {};
}
void Scene::gatherShadows(const Farm& farm, const Pass& shadow, V centre) {
    auto add = [&](int id) {
        const auto& b = farm.impacts.at(id);
        const auto& o = road.world.objects[id];
        if (!b.broken() || (o.instanced() && !b.detached) || (!o.movable() && !o.segmented() && o.cargo < 0))
            return;
        V delta = (b.detached ? b.wheelPos : b.base) - centre;
        if (o.segmented()) {
            const auto& shop = farm.shops.at(id);
            delta = glm::clamp(centre, shop.lo, shop.hi) - centre;
        }
        if (dot(delta, delta) > 18. * 18.)
            return;
        auto [it, fresh] = propShadows.try_emplace(id);
        if (fresh)
            it->second = shadowPart(o, assets, gpu.passes, shadow.draws.front());
        if (it->second.index)
            nearbyShadows.push_back(&it->second);
    };
    for (int id : farm.activeImpacts)
        if (!road.world.objects[id].segmented())
            add(id);
    for (const auto& [id, shop] : farm.shops)
        if (road.world.objects[id].segmented() && shop.quiet < .42)
            add(id);
    for (const auto& load : farm.cargo)
        if (load.moved && !load.body.crushed)
            add(load.body.owner);
    if (farm.resting.empty())
        return;
    for (int z = -2; z <= 2; ++z)
        for (int x = -2; x <= 2; ++x) {
            auto group = farm.resting.find(road.world.key(centre.x + 12. * x, centre.z + 12. * z));
            if (group != farm.resting.end())
                for (int id : group->second) {
                    const auto& b = farm.impacts.at(id);
                    if (!b.detached || road.world.key(b.wheelPos.x,b.wheelPos.z) == group->first)
                        add(id);
                }
        }
}
void Scene::swapSight(gpu::CommandEncoder& enc, Sight& s, bool out) {
    auto move = [&](const gpu::Texture& kept, const gpu::Texture& live, uint32_t mips) {
        for (uint32_t m = 0; m < mips; ++m) {
            gpu::TexelCopyTextureInfo from{}, to{};
            from.texture = out ? live : kept, to.texture = out ? kept : live;
            from.mipLevel = to.mipLevel = m;
            gpu::Extent3D size{max(1u, kept.GetWidth() >> m), max(1u, kept.GetHeight() >> m), kept.GetDepthOrArrayLayers()};
            enc.CopyTextureToTexture(&from, &to, &size);
        }
    };
    move(s.air, gpu.textures[gpu.air[0]], 1);
    move(s.foam, gpu.textures[gpu.foam[0]], 1);
    move(s.cube, gpu.textures[gpu.cubeMap], s.cube.GetMipLevelCount());
}
// Cars, people and falling stones, for the shutter: where they are and where they were in this view's last picture.
// Shutter needs the rigid transform of the two moving draw ranges. This
// samples the same six trains as shaders/adriatic.wgsl at the keel only.
static M hullFrame(const WildSurvey::Mooring& b, const Wind& wind) {
    const auto air=wind.blend();
    const double shoal=1.-glm::smoothstep(.5,7.5,b.depth);
    const double energy=(.23+.20*air.swell)*glm::smoothstep(-.07,.58,b.depth)*(1.-.21*shoal);
    const glm::dvec2 p(b.at.x,b.at.z), axis(cos(air.heading),sin(air.heading));
    static const glm::dvec4 trains[]={{.883,.469,.181,.49},{-.457,.889,.281,.358},{-.980,-.199,.398,.232},
                                      {.187,.982,.648,.144},{-.802,.598,1.087,.092},{.529,-.849,1.689,.051}};
    glm::dvec2 slope(0.);
    double heave=0.;
    for(int j=0;j<6;++j){
        const auto& v=trains[j];
        const double k=v.z, band=1.-glm::smoothstep(.84,2.58,k*1.54);
        if(band<=0.) break;
        const glm::dvec2 d(v.x,v.y), side(-d.y,d.x);
        const double a=k*dot(p,d), z=k*dot(p,side), t=sqrt(9.81*k)*wind.clock;
        const double group=.096*a+.174*z-.061*t+1.27*j;
        const double bend=.243*z+.81*sin(group);
        const double phase=a-t+.72*sin(bend)+.56*sin(group)+j*2.37;
        const double h=energy*v.w*band*glm::mix(.59,1.12,.5+.5*dot(d,axis));
        const double crest=.235+.118*shoal, q=sin(phase);
        const auto dg=(.096*d+.174*side)*cos(group);
        heave+=h*(q+crest*(q*q-.5));
        slope+=h*cos(phase)*(1.+2.*crest*q)*k*(d+.72*cos(bend)*(.243*side+.81*dg)+.56*dg);
    }
    const V up=normalize(V(-.79*slope.x,1.,-.79*slope.y)), along=normalize(V(1.,.79*slope.x,0.));
    return M(glm::dvec4(along,0.),glm::dvec4(up,0.),glm::dvec4(cross(along,up),0.),
             glm::dvec4(b.at+V(0.,.94*heave,0.),1.))*ry(b.yaw);
}
void Scene::motion(const Frame& f, const Frame& prev, const Traffic& traffic, int viewer) {
    auto& was = pasts[viewer];
    const bool known = !f.cut && frameNo - was.frame <= 2;
    auto near_ = [&](V at) { return length(at - f.pose.pos) < 320.; };
    const auto& c = f.car;
    V low(-c.tail() - .12, .03, -c.width() - .16), high(c.nose() + .12, c.stance.on ? c.stance.height + .08 : 1.38, c.width() + .16);
    if (const auto* shape = f.live && f.livery.recipe >= 0 ? fleet->shape(f.livery.recipe, f.livery.tuning) : nullptr) {
        low = glm::min(low, V(shape->low.x - .12, .03, shape->low.z - .3)), high = glm::max(high, shape->high + V(.12, .3, .3)); // with what is on the roof
        if(const auto* active=fleet->mountedBody()) cockpitMotion(*shutter,*active,f,prev);
    }
    shutter->vehicle(c.body, f.cut ? c.body : prev.car.body, low, high, -1, f.wreck.get(), known);
    vector<M> cars, stones;
    if (f.live)
        for (size_t i = 0; i < traffic.cars.size(); ++i) {
            const auto& o = traffic.cars[i];
            const M& shell=o.racer || o.loose ? o.body : o.m; cars.push_back(shell);
            if (!o.visible || !near_(V(o.m[3]))) continue;
            // One that was put somewhere else has no way behind it.
            const bool same = known && i < was.cars.size() && length(V(was.cars[i][3]) - V(o.m[3])) < 9.;
            // The figure traffic keeps its distance with is shorter than the car that is seen.
            V low(-o.length - .1, .03, -o.width - .14), high(o.length + .1, 1.72, o.width + .14);
            if (const auto* shape = o.livery.recipe >= 0 ? fleet->shape(o.livery.recipe, o.livery.tuning) : nullptr)
                low = V(shape->low.x - .12, .03, shape->low.z - .3), high = shape->high + V(.12, .14, .3);
            shutter->vehicle(shell, same ? was.cars[i] : shell, low, high, int(i), o.wreck.get(), same);
        }
    vector<pair<V, double>> folk;
    if (crowd)
        for (size_t i = 0; i < crowd->acts.size(); ++i) {
            const auto& a = crowd->acts[i];
            folk.emplace_back(a.at, a.head);
            if (!known || i >= was.people.size() || length(a.at - f.pose.pos) > 90. || a.lying) continue;
            const auto& [at, head] = was.people[i];
            const double way = length(a.at - at);
            if (way < 1e-4 || way > 1.) continue;
            shutter->moved(trans(a.at.x, a.at.y, a.at.z) * ry(-a.head), trans(at.x, at.y, at.z) * ry(-head), V(-.55, .04, -.55), V(.55, 2.05, .55));
        }
    if (f.live)
        for (size_t i = 0; i < traffic.slope.boulders.size(); ++i) {
            const auto& b = traffic.slope.boulders[i];
            stones.push_back(trans(b.pos.x, b.pos.y, b.pos.z) * M(glm::mat4_cast(b.turn)));
            if (b.age < 0. || b.asleep || !known || i >= was.stones.size() || !near_(b.pos) || length(V(was.stones[i][3]) - b.pos) > 6.) continue;
            shutter->moved(stones.back(), was.stones[i], V(-1.2 * b.radius), V(1.2 * b.radius));
        }
    if (f.live && known)
        for (const auto& b : traffic.lom.bodies) {
            if (b.asleep || b.chip || length(b.half) < .12 || length(b.pos - f.pose.pos) > 70. || length(b.pos - b.last) > 4.) continue;
            shutter->moved(trans(b.pos.x, b.pos.y, b.pos.z) * M(glm::mat4_cast(b.rot)), trans(b.last.x, b.last.y, b.last.z) * M(glm::mat4_cast(b.lastRot)), -b.half * 1.05, b.half * 1.05);
        }
    if (known) {
        vector<Fauna::Moved> beasts;
        fauna.moved(f.pose.pos, beasts);
        for (const auto& b : beasts) shutter->moved(b.now, b.was, b.low, b.high);
    }
    // What is shown besides: the truck of the breakdown service on its way.
    vector<M> shows;
    for (size_t i = 0; i < extras.size(); ++i) {
        shows.push_back(extras[i].frame);
        const auto* shape = fleet->shape(extras[i].recipe, extras[i].tuning);
        if (!shape || !near_(V(shows[i][3]))) continue;
        const bool same = known && i < was.shows.size() && length(V(was.shows[i][3]) - V(shows[i][3])) < 9.;
        shutter->moved(shows[i], same ? was.shows[i] : shows[i], V(shape->low) - V(.1, 0., .2), V(shape->high) + V(.1, .1, .2));
    }
    if (known)
        for (const auto& b : road.world.wild.moorings) {
            if (!near_(b.at)) continue;
            const M now=hullFrame(b,wind), old=hullFrame(b,was.breeze);
            const double L=b.halfLength, B=(b.sail ? .34 : .39)*L;
            shutter->moved(now,old,V(-1.045*L-.39,-.13,-B-.12),V(1.05*L,b.sail ? 1.94 : 2.17,B+.12));
            if (b.sail) shutter->moved(now,old,V(.17*L-.08,1.4,-.08),V(.17*L+.08,2.24*L,.08));
        }
    if (f.live) brushMotion(traffic.farm,was,f.pose.pos,known);
    else was.shrubs.clear();
    was.breeze=wind;
    was.shows = move(shows);
    was.cars = move(cars), was.stones = move(stones), was.people = move(folk), was.frame = frameNo;
}
void Scene::render(const Frame& f, const Frame& prev, const Traffic& traffic,
                   const function<void()>& beforeSubmit, int viewer) {
    frameNo++;
    aspect = viewer < 0 ? gpu.shape : 2. * gpu.shape;
    // Two views take turns with everything that is carried from one frame to the next.
    Sight* sight = viewer < 0 ? nullptr : &sights[viewer];
    // What was kept for another size of picture is of no use.
    if (sight && sight->air && (sight->air.GetWidth() != uint32_t(gpu.width) || sight->air.GetHeight() != uint32_t(gpu.height))) *sight = {};
    const bool blank = sight && !sight->ready;
    if (sight) {
        shadeAdapt = sight->shade, moonAdapt = sight->moon, face = sight->face;
        copy(sight->probe, sight->probe + 6, probe);
        if (viewer == 0) sky.lender = f.pose.pos;
    }
    sky.lent = viewer == 1;
    const int tick = sight ? frameNo / 2 : frameNo;
    if (!stage && viewer != 1) wind.step(clip(f.dt, 0., .1), f.pose.pos, f.clock.sky == 3 ? 1. : f.clock.rain, road.bridge(f.car.s));
    auto& c = f.car;
    const auto& wash = wild->stir(f, road, viewer > 0);
    animate(f, traffic, viewer>0);
    parade(f, traffic);
    auto film = fleet->rainOn(f,viewer>0,!f.live || road.below(c) ? 0. : road.tunnel(c.s,7.),wash);
    auto& pose = f.pose;
    const M plain = projection(pose, gpu.shape, sight != nullptr);
    // An upscaler gathers many pictures, every one of them moved by a part of a pixel.
    glm::dvec2 shift(0.);
    if (gpu.gathers) {
        const int i = tick % Upscaler::phases(gpu.width, gpu.pictureW) + 1;
        shift = {halton(i, 2) - .5, halton(i, 3) - .5};
    }
    M vw = view(pose), cam = inverse(vw), proj = trans(2. * shift.x / gpu.width, -2. * shift.y / gpu.height, 0.) * plain, vp = proj * vw;
    M last = projection(prev.pose, gpu.shape, sight != nullptr) * view(prev.pose);
    const double lens = lensOf(pose.fov, gpu.shape, sight != nullptr);
    V forward = -V(cam[2]), eye = pose.pos;
    sky.air = wind.pack(f.t);
    const auto light = sky.update(gpu, f.clock, c, eye, road.tunnel(c.s, 22), f.live, f.t, &road, &traffic.farm, &traffic);
    double sweep = abs(c.v / .348) * f.shutter / 60;
    set("car.lights", glm::vec4(f.live ? mix(1.2, 15, light.phase.w) : 9., mix(1.6, 26, smooth(.02, .2, c.brake)),
                                smooth(.03, .22, sweep), f.live && c.gear == 0 ? 1. : 0.));
    V sun = sky.direction;
    sunCam = inverse(glm::lookAt(c.pos + sun * 60., c.pos, V(0, 1, 0)));
    // Rebuild the district maps after destruction even under a fixed sun.
    // Coalesce simultaneous impacts and always publish the final resting pose.
    if (shadowDirty && (f.cut || !f.live || f.t >= nextDamageShadow || f.t + .25 < nextDamageShadow))
        sky.shadowDirection = V(0.);
    bool refresh = sky.refresh();
    if (refresh) {
        shadowDirty = false;
        nextDamageShadow = f.t + .24;
    }
    for (int i = 0; i < 2; i++) {
        auto& map = sky.areas[i];
        set(i ? "coastMat" : "shadowMat", glm::mat4(map.proj * map.view));
    }
    set("carMat", glm::mat4(sunProj * inverse(sunCam)));
    set("carInv", glm::mat4(inverse(c.frame)));
    set("time", f.t);
    set("boscoAutumn", f.live ? float(f.clock.season.colour() * (1. - f.clock.cover(170.))) : 0.f);
    set("dust.time", f.t);
    set("sim.time", f.t);
    set("sim.dt", clip(f.dt, 0, .1));
    set("sim.reset", f.cut ? 1 : 0);
    set("post.cam", glm::vec3(eye));
    set("post.fwd", glm::vec3(forward));
    set("post.right", glm::vec3(cam[0]));
    set("post.up", glm::vec3(cam[1]));
    double th = tan(lens * pi / 360);
    set("post.tanh", glm::vec2(th * aspect, th));
    set("post.prevVP", glm::mat4(last));
    set("post.ride", 1);
    set("post.indirect", contactLight ? 1.f : 0.f);
    // The box the blur knows cars by was made for the first one; others are measured against it.
    auto boxed = [](const M& frame, double nose, double tail, double height, double width) {
        return glm::mat4(glm::scale(glm::dmat4(1.), V(2.36 / (.5 * (nose + tail) + .08), 1.3 / (height + .06), 1.02 / (width + .13))) * glm::translate(glm::dmat4(1.), V(-.5 * (nose - tail), 0., 0.)) * inverse(frame));
    };
    set("post.rideInv", c.stance.on ? boxed(c.frame, c.stance.nose, c.stance.tail, c.stance.height, c.stance.width) : glm::mat4(inverse(c.frame)));
    {
        // Rivals close by and going the same way stay as sharp as the player's own car.
        array<glm::mat4, 2> pals{glm::mat4(0.f), glm::mat4(0.f)};
        array<double, 2> far_{34., 34.};
        if (f.live && f.sferza)
            for (const auto& o : traffic.cars) {
                if (!o.racer || !o.visible) continue;
                const double d = length(V(o.m[3]) - c.pos);
                if (d > far_[1] || length(o.velocity - V(c.frame[0]) * c.v - V(c.frame[2]) * c.vy) > 9.) continue;
                const auto box = boxed(o.m, o.length, o.length, 1.62, o.width);
                if (d < far_[0]) pals[1] = pals[0], far_[1] = far_[0], pals[0] = box, far_[0] = d;
                else pals[1] = box, far_[1] = d;
            }
        set("post.palA", pals[0]), set("post.palB", pals[1]);
    }
    set("post.rideVP", glm::mat4(last * prev.car.frame * inverse(c.frame)));
    set("post.blur", gpu.gathers ? 0. : f.shutter); // the upscaler wants it sharp, see Shutter
    set("post.time", f.t);
    set("post.fadeIn", f.fade);
    V pipe(-2.3, .62, 0);
    if (f.live && f.sferza) {
        auto& outlets = assets.db.at("sferza").at("exhaust");
        pipe = .5 * (vec(outlets[0]) + vec(outlets[1]));
        pipe.x += .08 * f.bodywork.dents[Bodywork::Tail];
    }
    if (c.stance.on && c.stance.pipes) {
        pipe=V(0.);
        for(int i=0;i<c.stance.pipes;++i) pipe+=c.stance.pipe[i];
        pipe/=double(c.stance.pipes);
    }
    V hot = V(c.body * glm::dvec4(pipe, 1));
    double dist = length(hot - eye), behind = -dot(normalize(hot - eye), V(c.frame[0])), v = abs(c.v);
    auto h = vp * glm::dvec4(hot, 1);
    set("post.heat", glm::vec4(.5 + .5 * h.x / h.w, .5 - .5 * h.y / h.w, .95 / (dist * th * 2),
                               (c.stance.on && !c.stance.pipes ? 0. : 1.) * smooth(-.1, -.6, behind) * (.35 + .65 * smooth(34, 8, v)) * smooth(14, 8, dist) *
                                   (c.coupled ? smooth(440., 870., c.headerK) : smooth(.5, 7, v))));
    set("post.heatFar", 2 + log(dist + 5));
    double into = dot(forward, sun), s = c.s;
    double open = mix(mix(.66, .94, smooth(-.8, .1, into)), .64, smooth(.15, .92, into));
    // The way into a tunnel darkens from sixty metres out.
    const auto bore = road.nearestTunnel(s);
    const bool through = !road.below(c);
    const double inside = through ? smooth(bore.from - 62, bore.from + 4, s) * (1 - smooth(bore.to - 4, bore.to + 38, s)) : 0.;
    const double street = 0.;
    double shade = street * (1 - smooth(4, 14, eye.y - c.pos.y));
    // A narrow street needs less compensation when the sun is high enough
    // to reach the paving. Preserve the tunnel adaptation.
    double skylight=smooth(.24,.79,sun.y)*(1.-.75*f.clock.rain);
    double streetGain=mix(2.25,1.94,smooth(.2,.9,into))*(1.-.38*skylight);
    // Eyes open up below the trees of the mountain forests.
    const auto& woods = road.world.wild;
    const double under = woods.ground ? woods.canopy(eye.x, eye.z) * (1. - smooth(5., 26., eye.y - road.world.height(eye.x, eye.z))) : 0.;
    // They also open in the shadow of a mountain. Three points of the view look for the sun over the ridges.
    double veiled = 0.;
    if (sun.y > .01)
        for (double ahead : {6., 45., 130.}) {
            const V from = V(eye.x, 0., eye.z) + V(forward.x, 0., forward.z) * ahead;
            const double base = max(road.world.height(from.x, from.z) + 1.5, 0.);
            for (double d : {18., 40., 75., 125., 190., 280., 400., 560., 780., 1100., 1500., 2100., 2900., 4000., 5400.})
                if (road.world.height(from.x + sun.x * d, from.z + sun.z * d) > base + sun.y * d) {
                    veiled += 1. / 3.;
                    break;
                }
        }
    shadeAdapt += (veiled - shadeAdapt) * (f.cut ? 1. : .022);
    const double low = smooth(.5, .12, sun.y);
    // The first and last light grazes the meadows and leaves them dim unless the view faces the sun.
    const double dusk = sun.y > .01 ? smooth(.26, .08, sun.y) * (1. - .7 * smooth(.2, .9, into)) : 0.;
    const double opened = min(1.95, mix(1., 1.3 + .5 * low, shadeAdapt * (1. - .45 * under)) * mix(1., 1.4, dusk));
    double original = open * mix(1, 2.35, inside) * mix(1, streetGain, shade) * mix(1., 1.42 + .3 * low, under * (1. - shade)) *
                      mix(1., opened, (1. - shade) * (1. - inside));
    // The eye closes against sunlit snow and opens under a storm at noon. In a narrow street it is open already.
    if (f.live) {
        const double glare = f.clock.cover(eye.y) * (1. - .75 * max(f.clock.snowfall, f.clock.rain)) * smooth(.02, .30, sun.y);
        original *= (1. - inside) * (mix(1., .64, glare) * mix(1., mix(1.44, 1., shade) + .55 * under, f.clock.rain * (1. - f.clock.snowfall))) + inside;
    }
    // Cloud cover cuts the sky contribution at night. Lift the lower end
    // of the film curve selectively, preserving headlight and sign contrast.
    const double overcast=f.live ? f.clock.rain*(1.-inside) : 0.;
    const double nightFill=.83+.28*shade+.47*overcast;
    // Away from lamps the eye adapts to moonlight and the peaks stay readable.
    const double starlit = woods.ground.covers(eye.x, eye.z) ? (1. - inside) * (1. - shade) : 0.;
    moonAdapt += (starlit - moonAdapt) * (f.cut ? 1. : .012);
    set("post.exposure", options().light * mix(original, .99 + .06 * inside + .13 * shade + .42 * moonAdapt, light.phase.x));
    set("post.fill", mix(mix(.25, 1.1, max({shade, inside * .7, street * .8, under * .55, shadeAdapt * .42, dusk * .42})), nightFill, light.phase.x));
    int k = tick % 16 + 1;
    set("post.res",glm::vec2(gpu.width,gpu.height));
    set("air.jitter", glm::vec2((halton(k, 2) - .5) / ceil(gpu.baseWidth / volScale),
                                (halton(k, 3) - .5) / ceil(gpu.baseHeight / volScale)));
    set("air.frame", tick % 64);
    bool jump = f.cut || frameNo == 1 || blank || length(eye - prev.pose.pos) > 12 ||
                dot(forward, normalize(prev.pose.look - prev.pose.pos)) < .97;
    set("air.blend", jump ? 1. : .1);
    V center = c.pos + V(c.frame[1]) * .75;
    int sides = jump || f.balanced != prev.balanced ? 6 : f.balanced || sight ? 1 : 2;
    if (sides == 6)
        face = 0;
    for (int i = 0; i < sides; i++)
        probe[(face + i) % 6] = center;
    auto& places = values["probe"];
    for (int i = 0; i < 6; i++)
        for (int j = 0; j < 3; j++)
            places[4 * i + j] = float(probe[i][j]);
    auto enc = gpu.device.CreateCommandEncoder();
    fleet->uploadRain(enc,f,viewer>0,film.valid() && film.get());
    fleet->prepare(eye, gpu.fineness() / (2. * tan(lens * pi / 360.)), values["probe"].data(), f.t, viewer > 0);
    crowd->prepare(vp, eye, gpu.fineness() / (2. * tan(lens * pi / 360.)), c.pos, sky.direction);
    if (gpu.gathers) {
        if (!shutter) shutter = make_unique<Shutter>(gpu);
        Shutter::Look l;
        l.view = vw, l.proj = plain, l.last = last, l.eye = eye;
        l.lens = {float(th * aspect), float(th)}, l.shift = shift;
        l.exposure = max(.02f, values["post.exposure"][0]), l.open = float(f.shutter);
        auto box = [&](const char* name) { glm::mat4 m; memcpy(&m, values[name].data(), sizeof m); return m; };
        l.own = box("post.rideInv"), l.ownLast = box("post.rideVP"), l.palA = box("post.palA"), l.palB = box("post.palB");
        // Transparent water sheets carry no rigid depth; keep asphalt temporal history sharp when dry.
        const bool ford = !wash.sheets.empty();
        const V reach = ford ? V(9., 2.4, 6.) : V(2.6, .22, 1.05);
        l.wake = glm::scale(M(1), V(1.) / reach) * trans(c.v < 0. ? (ford ? -3.5 : -1.3) : (ford ? 3.5 : 1.3), ford ? -.8 : 0., 0.) * inverse(c.frame);
        l.stirred = float(f.live ? (ford ? .88 : .11 * smooth(3., 18., abs(c.v))) : 0.);
        shutter->begin(l,viewer>0);
        motion(f, prev, traffic, viewer > 0);
        gpu.gatherer->open();
    }
    bool handed = false; // the first half of the frame has gone to the card
    // The world is drawn and lit: let the upscaler make the large picture of it, and go on with that.
    auto enlarge = [&] {
        shutter->gather(enc);
        gpu.uploadConstants();
        gpu.submit(enc, beforeSubmit);
        handed = true;
        Upscaler::Shot shot;
        shot.viewer = max(0, viewer), shot.x = float(shift.x), shot.y = float(shift.y);
        shot.exposure = max(.02f, values["post.exposure"][0]);
        shot.cut = f.cut || blank || frameNo == 1 || length(eye - prev.pose.pos) > 12.;
        shot.seconds = f.dt, shot.fov = lens * pi / 180.;
        gpu.gatherer->run(shot);
        enc = gpu.device.CreateCommandEncoder();
        shutter->develop(enc);
        set("post.res", glm::vec2(gpu.pictureW, gpu.pictureH));
    };
    {
        Wild::FrameInput in;
        in.view = vw;
        in.proj = proj;
        in.eye = eye;
        in.sun = sky.direction;
        in.centre = center;
        in.fov = lens;
        in.time = f.t;
        in.cut = f.cut || blank;
        in.viewer = viewer == 1;
        if (f.live) in.prints = &traffic.prints;
        if (gpu.gathers) in.finer = log2(double(gpu.width) / gpu.pictureW) - .75, in.phase = tick % 64;
        if (const auto way = road.nearestTunnel(c.s); way.to > way.from)
            for (int k = 0; k < 2; ++k) {
                const auto q = road.at(k ? way.to : way.from);
                in.mouth[k] = V(q.x, q.y, q.z);
            }
        else in.mouth[0] = in.mouth[1] = V(1e7, 0., 1e7);
        in.buried = inside > 0.;
        if (f.live) {
            in.snow = f.clock.snowpack;
            in.season = light.season;
            in.climate = light.climate;
            in.climate.w = float(f.clock.season.lasting());
        }
        in.town = glm::mat4(sky.areas[0].proj * sky.areas[0].view);
        in.coast = glm::mat4(sky.areas[1].proj * sky.areas[1].view);
        in.car = glm::mat4(sunProj * inverse(sunCam));
        if (f.live && f.livery.recipe >= 0) {
            if (const auto* shape = fleet->shape(f.livery.recipe, f.livery.tuning)) {
                unsigned lost = 0;
                if (f.wreck) for (int i = 0; i < 4; ++i) if (f.wreck->lost[i]) lost |= 1u << i;
                in.floorpan = glm::vec4(.5 * (shape->high.x + shape->low.x), .5 * (shape->high.x - shape->low.x),
                                        shape->halfWidth, float(lost));
                const auto& h = shape->hubs;
                in.axles = glm::vec4(h[0].x, abs(h[0].z), h[2].x, abs(h[2].z));
            }
        }
        {
            vector<Wild::Stone> stones;
            if (f.live)
                for (const auto& b : traffic.slope.boulders)
                    if (b.age >= 0. && b.stone < 0) stones.push_back({b.pos, b.turn, b.radius, b.model, b.snow});
            wild->loose(stones);
            // Stones of the map that somebody has knocked out of their places, and those that have gone home.
            static unordered_map<int, pair<const float*, uint64_t>> away;
            for (const auto& b : traffic.slope.boulders)
                if (f.live && b.stone >= 0) {
                    auto& s = away[b.stone];
                    if (!s.first || !b.asleep || s.second + 30 > frameNo) {
                        const glm::mat4 now(b.matrix());
                        if (s.first && b.asleep) {} else s.second = frameNo;
                        wild->pose(WildSurvey::buffer, b.stone, b.home, glm::value_ptr(now));
                    }
                    s.first = b.home;
                }
            for (auto it = away.begin(); it != away.end();)
                if (f.live && any_of(traffic.slope.boulders.begin(), traffic.slope.boulders.end(), [&](const auto& b) { return b.stone == it->first; })) ++it;
                else wild->pose(WildSurvey::buffer, it->first, it->second.first, nullptr), it = away.erase(it);
        }
        {
            // What the wheels throw up. Every view adds its own driver, time passes once.
            static vector<Spray::Bit> solid, soft;
            solid.clear(), soft.clear();
            if (!f.live || f.cut) spray.clear();
            else {
                if (f.dt > 0.) spray.tear(f.car, f.dt);
                if (viewer <= 0 && f.dt > 0.) spray.tear(traffic, f.car.pos, f.dt, f.clock.water), spray.step(f.dt, V(f.car.air.wind));
                spray.collect(f.pose.pos, solid, soft);
            }
            wild->sprayed(solid.data(), int(solid.size()), soft.data(), int(soft.size()));
            // The animals: every car that moves is a reason to look up, a fast one to be gone.
            static vector<Fauna::Row> rows;
            rows.clear();
            if (f.live) {
                if (viewer <= 0 && f.dt > 0. && !f.photo) {
                    vector<Fauna::Danger> cars{{f.car.pos, V(cos(f.car.h) * f.car.v - sin(f.car.h) * f.car.vy, 0., sin(f.car.h) * f.car.v + cos(f.car.h) * f.car.vy), 2.}};
                    for (const auto& o : traffic.cars) if (o.visible && !o.parked && length(V(o.m[3]) - f.pose.pos) < 220.) cars.push_back({V(o.m[3]), o.racer || o.loose ? V(o.velocity) : V(o.m[0]) * abs(o.speed), 2.});
                    fauna.step(min(f.dt, .1), f.t, f.pose.pos, cars, smooth(.16, -.14, cos(f.clock.arc())), f.clock.rain);
                }
                fauna.collect(f.pose.pos, rows);
            }
            wild->beasts(rows, f.pose.pos);
        }
        if (f.live) {
            // Everything that gives way, whole or in pieces, and the holes in the map where it stood.
            static vector<Lom::Chip> all;
            all.clear();
            const auto vp = transpose(proj * vw);
            const glm::dvec4 planes[]{vp[3] + vp[0], vp[3] - vp[0], vp[3] + vp[1], vp[3] - vp[1]};
            const_cast<Traffic&>(traffic).lom.draw(f.pose.pos, 210., all, [&](V at, double r) {
                if (length(at - f.pose.pos) < 45.) return true; // may still throw a shadow into the picture
                for (const auto& p : planes) if (dot(p, glm::dvec4(at, 1.)) < -(r + 2.) * length(V(p))) return false;
                return true;
            });
            static vector<Wild::Chip> chips;
            chips.assign(reinterpret_cast<const Wild::Chip*>(all.data()), reinterpret_cast<const Wild::Chip*>(all.data()) + all.size());
            wild->chips(chips);
            if (holesShown != traffic.lom.holeVersion) {
                holesShown = traffic.lom.holeVersion;
                vector<Wild::Hole> list;
                for (const auto& h : traffic.lom.holes) list.push_back({h.at, h.half, h.yaw});
                wild->holes(list);
            }
        } else wild->chips({});
        wild->prepare(enc, in, refresh, sky.areas[1].proj * sky.areas[1].view);
        for (int i = 0; i < sides; i++) {
            const int side = (face + i) % 6;
            auto eyeOf = cube[side];
            eyeOf[3] = glm::dvec4(center, 1);
            wild->reflection(WildView::Id(WildView::Cube0 + side), cubeProj * inverse(eyeOf), center);
        }
        fleet->prepareMirrors(plain * vw);
        wild->flush(enc);
        fleet->drawMirrors(enc);
    }
    auto copyTexture = [&](int src, int dst) {
        gpu::TexelCopyTextureInfo from{}, to{};
        from.texture = gpu.textures[src];
        to.texture = gpu.textures[dst];
        gpu::Extent3D size{from.texture.GetWidth(), from.texture.GetHeight(), 1};
        enc.CopyTextureToTexture(&from, &to, &size);
    };
    if (sight) {
        auto keep = [&](gpu::Texture& to, int from) {
            const auto& t = gpu.textures[from];
            if (to && to.GetWidth() == t.GetWidth() && to.GetHeight() == t.GetHeight()) return;
            gpu::TextureDescriptor d{};
            d.size = {t.GetWidth(), t.GetHeight(), t.GetDepthOrArrayLayers()};
            d.format = t.GetFormat();
            d.mipLevelCount = t.GetMipLevelCount();
            d.usage = gpu::TextureUsage::CopySrc | gpu::TextureUsage::CopyDst;
            to = gpu.device.CreateTexture(&d);
        };
        keep(sight->air, gpu.air[0]), keep(sight->foam, gpu.foam[0]), keep(sight->cube, gpu.cubeMap);
        if (!blank) swapSight(enc, *sight, false);
    }
    // Each cube face owns its uniforms. Reuse immutable buffers across passes.
    for (auto& p : gpu.passes) {
        if (gpu.gathers && &p == &gpu.passes[gpu.afterLight]) enlarge();
        if (p.stage == "init")
            continue;
        if (p.stage.starts_with("district")) {
            if (refresh) {
                auto& map = sky.areas[p.stage.back() - '0'];
                gpu.opening = {};
                if (p.stage.back() == '1')
                    gpu.opening = [&](gpu::RenderPassEncoder& pass) { wild->draw(pass, WildView::District); };
                const M clipT = transpose(map.proj * map.view);
                const glm::dvec4 planes[] = {clipT[3]+clipT[0], clipT[3]-clipT[0], clipT[3]+clipT[1],
                                              clipT[3]-clipT[1], clipT[2], clipT[3]-clipT[2]};
                gpu.run(enc, p, [&](const Draw& draw) {
                    // Canopies and their depth twins share instance data.
                    // Only reject a complete tree batch outside a light plane,
                    // including any trunks displaced by collisions.
                    if(draw.object>0 && size_t(draw.object)<nodes.size() &&
                       nodes[draw.object].radius>0. && !draw.vertices.empty()) {
                        const auto& tree=nodes[draw.object];
                        const auto& moved=displaced[draw.vertices.back()];
                        if(moved.empty()) {
                            auto centre=tree.m*glm::dvec4(tree.center,1.);
                            for(const auto& plane:planes)
                                if(dot(centre,plane)<-tree.radius*length(V(plane)))
                                    return false;
                        }
                    }
                    for (int id : draw.uniforms) {
                        if (written[id] == frameNo)
                            continue;
                        written[id] = frameNo;
                        auto& u = gpu.params[id];
                        for (auto& field : u.fields) {
                            if (field.key != "cameraProjectionMatrix" && field.key != "cameraViewMatrix")
                                continue;
                            glm::mat4 value(field.key == "cameraProjectionMatrix" ? map.proj : map.view);
                            memcpy(gpu.record(u)+field.offset,glm::value_ptr(value),sizeof(value));
                            gpu.change(u);
                        }
                    }
                    return true;
                }, 0., nullptr, planes);
                gpu.opening = {};
            }
            continue;
        }
        bool shadow = p.stage == "shadow", main = p.stage == "scene", reflection = p.stage.starts_with("cube");
        if (main && p.draws.front().object == 0)
            continue;
        int side = reflection ? p.stage.back() - '0' : 0;
        if (reflection) {
            if ((side + 6 - face) % 6 >= sides)
                continue;
            // Generate all reflection mips only after the last active face.
            if (!p.draws[0].object && side != (face + sides - 1) % 6)
                continue;
        }
        if (!p.draws[0].object) {
            gpu.run(enc, p);
            continue;
        }
        M projectionNow = proj, viewNow = vw;
        if (shadow) {
            projectionNow = sunProj;
            viewNow = inverse(sunCam);
            nearbyShadows.clear();
            if (f.live)
                gatherShadows(traffic.farm, p, c.pos);
        }
        if (reflection) {
            cube[side][3] = glm::dvec4(center, 1);
            projectionNow = cubeProj;
            viewNow = inverse(cube[side]);
        }
        set("cameraProjectionMatrix", glm::mat4(projectionNow));
        set("cameraViewMatrix", glm::mat4(viewNow));
        set("camPos", glm::vec3(reflection ? center : eye));
        M clipT = transpose(projectionNow * viewNow);
        glm::dvec4 planes[] = {
            clipT[3] + clipT[0], clipT[3] - clipT[0], clipT[3] + clipT[1], clipT[3] - clipT[1], clipT[2],
            clipT[3] - clipT[2]};
        for (auto& row : planes)
            row /= length(V(row));
        gpu.opening = {};
        gpu.closing = {};
        const bool world = p.world;
        const bool fading = world && f.live && c.ghost > 0.;
        gpu.glazing = {};
        if (world) {
            if (!fading && fleet->wetCabin()) gpu.glazing = [&](gpu::RenderPassEncoder& pass) { fleet->glass(pass, Fleet::Hero); };
            gpu.opening = [&, fading](gpu::RenderPassEncoder& pass) {
                fleet->solid(pass, WildView::Main, vp, fading ? Fleet::Others : Fleet::Everything);
                if (stage) stage->solid(pass, vp, eye);
                crowd->solid(pass);
                wild->draw(pass, WildView::Main);
            };
            gpu.closing = [&](gpu::RenderPassEncoder& pass, bool split, bool car) {
                wild->nothing(pass);
                if (!split || !car) crowd->shade(pass);
                if (stage && (!split || !car)) stage->glow(pass);
                if (split && car) fleet->solid(pass, WildView::Main, vp, Fleet::Hero);
                fleet->glass(pass, !split && !gpu.glazing ? Fleet::Everything : car ? Fleet::Hero : Fleet::Others);
                if (!split || !car) wild->dust(pass);
            };
        }
        if (shadow) gpu.closing = [&](gpu::RenderPassEncoder& pass, bool, bool) {
            fleet->shadow(pass, projectionNow * viewNow);
            if (stage) stage->shadow(pass, projectionNow * viewNow);
            crowd->shadow(pass, projectionNow * viewNow);
        };
        gpu.hidden = {};
        if (world && !showHidden) gpu.hidden = [&](const V& lo, const V& hi) { return wild->hides(lo, hi); };
        if (reflection)
            gpu.opening = [&, side](gpu::RenderPassEncoder& pass) {
                wild->draw(pass, WildView::Id(WildView::Cube0 + side));
                fleet->solid(pass, WildView::Id(WildView::Cube0 + side), projectionNow * viewNow);
            };
        gpu.run(
            enc, p,
            [&](const Draw& d) {
                auto& node = nodes[d.object];
                Model* model = node.name.empty() ? nullptr : &models.at(node.name);
                if (model && !model->visible)
                    return false;
                if (world && find(d.vertices.begin(), d.vertices.end(), peopleBuffer) != d.vertices.end())
                    return false;
                // The main view covers 60 km, the reflection cube only 26.
                // Keep the sky behind the last visible islands in each projection.
                if ((world || reflection) && node.name == "sky") {
                    auto& dome = model->m;
                    dome[0][0] = dome[1][1] = dome[2][2] = world ? 54000. : 15600.;
                }
                const M& m = model ? model->m : node.m;
                if (node.radius >= 0) {
                    auto point = m * glm::dvec4(node.center, 1);
                    double rad = node.radius;
                    auto visible = [&](glm::dvec4 pos, double radius) {
                        if (node.reach && length(V(pos) - eye) > node.reach + radius)
                            return false;
                        for (const auto& row : planes)
                            if (dot(pos,row) < -radius)
                                return false;
                        return true;
                    };
                    if (!visible(point,rad)) {
                        // Mesh positions are in slot zero, instance poses
                        // (notably the detached front wheel) in the last slot.
                        auto moved = [&](int buf) {
                            for (const auto& item : displaced[buf])
                                if (visible(glm::dvec4(V(item),1.),item.w))
                                    return true;
                            return false;
                        };
                        if (d.vertices.empty() || displacedBuffers.empty() ||
                            (!moved(d.vertices.front()) && (d.vertices.size()==1 || !moved(d.vertices.back()))))
                            return false;
                    } else if (gpu.hidden && rad > 0. && gpu.hidden(V(point) - rad, V(point) + rad) &&
                               none_of(d.vertices.begin(), d.vertices.end(), [&](int b) { return !displaced[b].empty(); }))
                        return false; // a hill stands before all of it
                }
                for (int id : d.uniforms) {
                    if (written[id] == frameNo)
                        continue;
                    written[id] = frameNo;
                    auto& u = gpu.params[id];
                    bool changed = false;
                    for (auto& field : u.fields) {
                        auto& key = field.key;
                        float* out = gpu.record(u) + field.offset;
                        auto update = [&](const float* src, size_t n) {
                            if (memcmp(out, src, n) == 0) return;
                            memcpy(out, src, n);
                            changed = true;
                        };
                        if (field.model) {
                            if (!model)
                                continue;
                            if (field.count == 16) {
                                auto mat = glm::mat4(m);
                                update(glm::value_ptr(mat), 64);
                            } else if (field.count == 12) {
                                auto normal = glm::mat3(transpose(inverse(glm::dmat3(m))));
                                for (int j = 0; j < 3; j++, out += 4)
                                    update(glm::value_ptr(normal[j]), 12);
                            } else
                                continue;
                        } else {
                            if(!field.input) {
                                // unordered_map rehash preserves pointers to elements.
                                auto it = values.find(key.starts_with("UniformBuffer_") ? "probe" : key);
                                if (it == values.end()) continue;
                                if (field.count>int(it->second.size())) throw runtime_error("Uniform input too short");
                                field.input=it->second.data();
                            }
                            update(field.input, 4 * field.count);
                        }
                    }
                    if (changed) gpu.change(u);
                }
                return true;
            },
            main && f.live ? .54 * c.ghost : 0, shadow ? &nearbyShadows : nullptr, planes);
        gpu.glazing = {}; gpu.opening = {}; gpu.closing = {};
    }
    copyTexture(gpu.air[1], gpu.air[0]);
    copyTexture(gpu.foam[1], gpu.foam[0]);
    if (sight) {
        swapSight(enc, *sight, true);
        gpu::TexelCopyTextureInfo from{gpu.textures[gpu.output]}, to{gpu.whole, 0, {0, uint32_t(viewer * gpu.pictureH), 0}};
        gpu::Extent3D size{uint32_t(gpu.pictureW), uint32_t(gpu.pictureH), 1};
        enc.CopyTextureToTexture(&from, &to, &size);
    }
    gpu.uploadConstants();
    gpu.submit(enc, handed ? function<void()>() : beforeSubmit);
    face = (face + sides) % 6;
    if (sight) sight->shade = shadeAdapt, sight->moon = moonAdapt, sight->face = face, copy(probe, probe + 6, sight->probe), sight->ready = true;
}
} // namespace coast
