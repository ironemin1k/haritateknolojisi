// What the car meets in the world, and how the scene shows the damage.
#include "world_parts.h"
#include "shutter.h"
namespace coast {

namespace {
// Same remaining branch load as tree.wgsl. Spending the difference
// prevents a stationary car from shaking the same snow loose every tick.
void shakeCrown(const Traffic& traffic, const Road::Landscape::Object& tree, V hit,
                double prior, double damage) {
    const double load=traffic.cover(tree.centre.y+tree.half.y*.4);
    const double loss=smooth(.002,.39,damage)-smooth(.002,.39,prior);
    if (load<.25 || loss<=.001) return;
    const auto& survey=traffic.road.world.wild;
    const auto& plant=survey.stands[WildSurvey::Trees].data[tree.first];
    const auto& model=survey.bodies.at(plant.kind());
    if (model.skin.empty()) return;
    const auto matrix=M(glm::make_mat4(tree.source));
    const double share=load*sqrt(loss);
    const int clusters=1+int(share*11.);
    const double spread=clip(model.spread*plant.scale()*model.scale*.13,.12,.54);
    const double speed=length(hit);
    auto& puffs=const_cast<Traffic&>(traffic).lom.puffs;
    unsigned seed=unsigned(tree.first)*2654435761u+unsigned(prior*31231.);
    for(int k=0; k<clusters; ++k) {
        seed=seed*1664525u+1013904223u;
        const auto p=model.skin[(seed>>8)%model.skin.size()];
        const V point=V(matrix*glm::dvec4(p,1.));
        const double h=clip((point.y-tree.centre.y)/tree.half.y,-1.,1.);
        const V vel=hit*(min(2.8,.15*speed)/max(.1,speed))*(.8+.45*h);
        puffs.push_back({point,vel,spread,spread*1.3,share,false,true});
    }
}

// Slice the original mesh between sill and roof. Only neighbours that
// already passed the world grid and the cheap box test reach this point.
double rockContact(const Road::Landscape::Object& o, V centre, V forward, V side, double half, double width,
                   V& normal) {
    using Point = glm::dvec2;
    array<Point, 192> points;
    int n = 0;
    auto read = [&](int i) {
        auto v = o.source + 3 * i;
        return V(v[0], v[1], v[2]) - centre;
    };
    for (int i = 0; i < 96; ++i) {
        const int corners = i < 72 ? 4 : 3;
        V a = read(i), b = read(i % corners == corners - 1 ? i + 1 - corners : i + 1);
        if (a.y >= .075 && a.y <= 1.3)
            points[n++] = {a.x, a.z};
        for (double y : {.075, 1.3})
            if ((a.y < y && b.y > y) || (a.y > y && b.y < y)) {
                V p = a + (b - a) * ((y - a.y) / (b.y - a.y));
                points[n++] = {p.x, p.z};
            }
    }
    if (n < 3)
        return 0.;
    sort(points.begin(), points.begin() + n,
         [](Point a, Point b) { return a.x < b.x || (a.x == b.x && a.y < b.y); });
    array<Point, 384> hull;
    int k = 0;
    auto append = [&](Point p, int start) {
        while (k >= start + 2) {
            Point a = hull[k - 1] - hull[k - 2], b = p - hull[k - 1];
            if (a.x * b.y - a.y * b.x > 1.e-9)
                break;
            --k;
        }
        hull[k++] = p;
    };
    for (int i = 0; i < n; ++i)
        append(points[i], 0);
    int split = k - 1;
    for (int i = n - 2; i >= 0; --i)
        append(points[i], split);
    if (--k < 3)
        return 0.;
    double depth = 1.e4;
    auto test = [&](V axis, double edge) {
        double distance = half * abs(dot(axis, forward)) + width * abs(dot(axis, side)) + edge;
        if (distance < depth) {
            depth = distance;
            normal = axis;
        }
    };
    for (V a : {forward, side}) {
        double lo = 1e4, hi = -1e4;
        for (int i = 0; i < k; ++i) {
            double v = hull[i].x * a.x + hull[i].y * a.z;
            lo = min(lo, v);
            hi = max(hi, v);
        }
        test(a, hi);
        test(-a, -lo);
        if (depth <= 0.)
            return 0.;
    }
    for (int i = 0; i < k; ++i) {
        Point p = hull[i], edge = hull[i + 1] - p;
        if (dot(edge, edge) < 1e-12)
            continue;
        V axis = normalize(V(edge.y, 0, -edge.x));
        test(axis, p.x * axis.x + p.y * axis.z);
        if (depth <= 0.)
            return 0.;
    }
    return depth;
}

// A cliff of thirty metres is no box. Slice its own surface between sill and roof, inside the outline of the car alone:
// hollows stay open and the push is no deeper than the bodywork went in.
double cliffContact(const WildSurvey& wild, const Road::Landscape::Object& o, V centre, V forward, V side, double half,
                    double width, V& normal) {
    const auto& plant = wild.stands[WildSurvey::Rocks].data[o.first - WildSurvey::Rocks * WildSurvey::block];
    const auto& body = wild.bodies[plant.kind()];
    const double size = plant.scale() * body.scale, reach = hypot(half, width);
    const glm::dquat turn = glm::angleAxis(plant.yaw(), up);
    const glm::dmat3 frame = glm::mat3_cast(turn) * size;
    const V root = V(plant.p) - centre;
    // Where the slices lie, and which way the rock faces there.
    double lo[2] = {1e4, 1e4}, hi[2] = {-1e4, -1e4};
    glm::dvec2 facing(0.);
    thread_local vector<glm::dvec2> marks;
    marks.clear();
    for (size_t i = 0; i + 2 < body.skin.size(); i += 3) {
        V c[3];
        for (int k = 0; k < 3; ++k) c[k] = root + frame * V(body.skin[i + k]);
        const double low = min(c[0].y, min(c[1].y, c[2].y)), high = max(c[0].y, max(c[1].y, c[2].y));
        if (high < .075 || low > 1.3 || min(c[0].x, min(c[1].x, c[2].x)) > reach || max(c[0].x, max(c[1].x, c[2].x)) < -reach ||
            min(c[0].z, min(c[1].z, c[2].z)) > reach || max(c[0].z, max(c[1].z, c[2].z)) < -reach)
            continue;
        const V n = cross(c[1] - c[0], c[2] - c[0]);
        for (double y = .075; y < 1.35; y += .175) {
            if (y <= low || y >= high) continue;
            glm::dvec2 cut[2];
            int found = 0;
            for (int k = 0; k < 3 && found < 2; ++k) {
                const V a = c[k], b = c[(k + 1) % 3];
                if ((a.y - y) * (b.y - y) > 0. || a.y == b.y) continue;
                const V p = mix(a, b, (y - a.y) / (b.y - a.y));
                cut[found++] = {dot(p, forward), dot(p, side)};
            }
            if (found < 2) continue;
            // Keep the part of the slice inside the outline.
            const glm::dvec2 d = cut[1] - cut[0], box(half, width);
            double from = 0., to = 1.;
            for (int k = 0; k < 2; ++k) {
                if (abs(d[k]) < 1e-9) {
                    if (abs(cut[0][k]) > box[k]) to = -1.;
                    continue;
                }
                const double a = (-box[k] - cut[0][k]) / d[k], b = (box[k] - cut[0][k]) / d[k];
                from = max(from, min(a, b));
                to = min(to, max(a, b));
            }
            if (from >= to) continue;
            for (double t : {from, to}) {
                const auto p = cut[0] + d * t;
                marks.push_back(p);
                for (int k = 0; k < 2; ++k) lo[k] = min(lo[k], p[k]), hi[k] = max(hi[k], p[k]);
            }
            const glm::dvec2 out(dot(n, forward), dot(n, side));
            if (const double l = length(out); l > 1e-9) facing += out / l * length(d) * (to - from);
        }
    }
    if (marks.empty()) return 0.;
    const double clear = length(facing);
    const glm::dvec2 away = clear > .02 ? facing / clear : glm::dvec2(0.);
    double depth = 1e4;
    auto test = [&](glm::dvec2 axis, double edge) {
        if (clear > .02 && dot(axis, away) < .2) return; // never deeper into the rock
        const double d = half * abs(axis.x) + width * abs(axis.y) + edge;
        if (d < depth) depth = d, normal = forward * axis.x + side * axis.y;
    };
    test({1., 0.}, hi[0]);
    test({-1., 0.}, -lo[0]);
    test({0., 1.}, hi[1]);
    test({0., -1.}, -lo[1]);
    if (clear > .02) {
        double edge = -1e4;
        for (auto p : marks) edge = max(edge, dot(p, away));
        test(away, edge);
    }
    return depth;
}

} // namespace
// Supply the upscaler with the displacement of the pressed part of the
// canopy only. The root and the far side keep the camera motion vector.
void Scene::brushMotion(const Farm& farm, Past& was, V eye, bool known) {
    unordered_map<int,M> now;
    for (const auto& [id,v] : farm.pressed) {
        if (!v.flexible || v.bend<.006f) continue;
        const auto& p=road.world.plants[id];
        const auto* m=p.matrix;
        const V base(m[12],m[13],m[14]);
        if (length(base-eye)>58.) continue;
        const double h=p.height,r=p.radius;
        const V contact(v.contactX,0.,v.contactZ);
        const double radius=r*(1.03-.42*length(contact));
        const V centre=base+contact*r;
        auto& a=now[id];
        a=trans(centre.x,centre.y,centre.z);
        a[1]=glm::dvec4(v.dx*v.bend*.53,1.-v.bend*.71,v.dz*v.bend*.53,0.);
        const auto old=was.shrubs.find(id);
        if (known && old!=was.shrubs.end() && length(V(a[1]-old->second[1]))>.003)
            shutter->moved(a,old->second,V(-radius,.14*h,-radius),V(radius,h,radius));
    }
    was.shrubs=move(now);
}
void Scene::vegetation(const Farm& farm, bool live) {
    if (live && damageSource == &farm && brushRevision == farm.brushRevision)
        return;
    brushRevision = farm.brushRevision;
    for (auto it = shownPlants.begin(); it != shownPlants.end();) {
        if (live && farm.pressed.contains(it->first)) {
            ++it;
            continue;
        }
        const auto& p = road.world.plants[it->first];
        if (p.matrix && !wild->pose(p.buffer, p.instance, p.matrix, nullptr))
            gpu.queue.WriteBuffer(gpu.buffers[p.buffer], size_t(p.instance) * 64, p.matrix, 64);
        if (auto flower = road.world.flowers.find(it->first); flower != road.world.flowers.end()) {
            const auto& g = flower->second;
            gpu.queue.WriteBuffer(gpu.buffers[g.buffer], size_t(g.first) * 12, g.source, size_t(g.count) * 12);
        }
        it = shownPlants.erase(it);
    }
    if (!live)
        return;
    vector<glm::vec3> petals;
    for (auto& [id, v] : farm.pressed) {
        auto& p = road.world.plants[id];
        glm::vec3 state(v.bend, v.dx, v.dz);
        auto old = shownPlants.find(id);
        glm::vec2 contact(v.contactX,v.contactZ);
        if (old != shownPlants.end() && length(old->second.bend - state) < (v.flexible ? .002f : .035f)
            && length(old->second.contact - contact) < .006f) continue;
        shownPlants[id] = {state,contact};
        if (v.flexible) {
            // A negative load identifies an elastic pose. The stem matrix
            // is unchanged. The shader evaluates pressure per branch.
            wild->pose(p.buffer,p.instance,p.matrix,p.matrix,
                       glm::vec4(-v.bend,atan2(v.dz,v.dx),v.contactX,v.contactZ));
            continue;
        }
        if (auto flower = road.world.flowers.find(id); flower != road.world.flowers.end()) {
            const auto& g = flower->second;
            petals.resize(g.count);
            for (int n = 0; n < g.count; ++n) {
                auto a = g.source + 3 * n;
                double h = max(0., a[1] - g.root.y);
                double bend = h * v.bend;
                petals[n] = glm::vec3(a[0] + .65 * v.dx * bend, a[1] - .93 * bend, a[2] + .65 * v.dz * bend);
            }
            gpu.queue.WriteBuffer(gpu.buffers[g.buffer], size_t(g.first) * 12, petals.data(), size_t(g.count) * 12);
        }
        if (!p.matrix)
            continue;
        glm::mat4 m = glm::make_mat4(p.matrix);
        m[1] = glm::vec4(v.dx * v.bend * .65f, 1.f - .93f * v.bend, v.dz * v.bend * .65f, 0.f) * p.matrix[5];
        if (!wild->pose(p.buffer, p.instance, p.matrix, glm::value_ptr(m)))
            gpu.queue.WriteBuffer(gpu.buffers[p.buffer], size_t(p.instance) * 64, glm::value_ptr(m), 64);
    }
}

// Ground debris contacts are resolved in debris.cpp.

double Driver::worldContacts() {
    auto& world = road.world;
    auto& farm = traffic.farm;
    world.grow(q.x, q.z);
    farm.settle(stepTime, q, traffic.water);
    farm.nudgeTrunks(q);
    farm.cargoStep(q, stepTime);
    if (q.coupled) {
        hit = max(hit, farm.harbour(q, stepTime, bodywork));
        farm.bendPlants(stepTime, q, traffic.lom);
        farm.scatterLoose(stepTime, q);
    }
    auto cell = world.cells.find(world.key(q.x, q.z));
    if (cell == world.cells.end())
        return 0;
    V forward(cos(q.h), 0, sin(q.h)), side(-forward.z, 0, forward.x), middle = forward * q.centre();
    double half = (q.nose() + q.tail()) * .5, width = q.width(), rub = 0;
    double floor = q.ride.active ? q.ride.y : road.ground(q.x, q.z);
    for (int id : cell->second) {
        const auto& o = world.objects[id];
        if (o.cargo >= 0)
            continue;
        V delta = V(q.x, 0, q.z) + middle - o.centre;
        if (o.kind == "gravel") {
            // Loose limestone below the sill is kicked up by the tyres.
            if (abs(q.v) < 1. || q.ride.airborne() || farm.impacts.contains(id) || abs(delta.x) > 2.3 ||
                abs(delta.z) > 2.3 || abs(o.centre.y - floor) > .65)
                continue;
            double along = dot(middle - delta, forward), across = dot(middle - delta, side);
            for (int wheel = 0; wheel < 4; ++wheel) {
                if (abs(along - q.axle(wheel)) > .19 + abs(q.v) * stepTime * .5 ||
                    abs(across - q.trackOffset(wheel)) > .14 + o.half.x)
                    continue;
                auto& b = farm.impacts[id];
                farm.wake(id, b);
                b.damage = 1.;
                b.contactDelay = .21;
                b.base = o.centre;
                b.axis = side;
                b.spin = abs(q.v);
                b.velocity = (up * .49 + side * (.65 * sign(across)) - forward * (.45 * sign(q.v))) *
                             min(5., .11 * abs(q.v));
                break;
            }
            continue;
        }
        bool fitting = o.fitting();
        if (max(abs(delta.x), abs(delta.z)) > o.half.x + o.half.z + (fitting ? 4. : 3.))
            continue;
        double centreY = o.centre.y;
        if (o.kind == "fence")
            centreY += clip(o.cosine * delta.x - o.sine * delta.z, -o.half.x, o.half.x) * tan(o.lean);
        if (!fitting && (floor + .075 > centreY + o.half.y || floor + 1.3 < centreY - o.half.y))
            continue;
        auto old = farm.impacts.find(id);
        if (old != farm.impacts.end() && old->second.broken())
            continue;
        V x(o.cosine, 0, -o.sine), z(o.sine, 0, o.cosine);
        V normal{}, contact{};
        double depth = 1.e4;
        if (fitting)
            depth = farm.fittingContact(id, q, V(q.x, floor, q.z), forward, side, normal, contact);
        else {
            // A festival car beside a wall slides past the joints of its blocks, and a post or a trunk
            // that catches only a corner turns it aside.
            const bool beside = nature.on && o.half.x > o.half.z * 1.8 && abs(dot(z, delta)) > o.half.z + .35 * width;
            const bool slender = nature.on && max(o.half.x, o.half.z) < .5;
            double least = 1.e4;
            int face = -1;
            for (V axis : {x, z, forward, side}) {
                ++face;
                double gap = dot(axis, delta);
                double d = half * abs(dot(axis, forward)) + width * abs(dot(axis, side)) +
                           o.half.x * abs(dot(axis, x)) + o.half.z * abs(dot(axis, z)) - abs(gap);
                const double cost = d + (d > 0. && ((beside && face != 1) || (slender && face != 3)) ? beside && face == 0 ? 50. : beside && face == 2 ? 4. : slender ? .6 : 0. : 0.);
                if (cost < least) {
                    least = cost;
                    depth = d;
                    normal = gap < 0 ? -axis : axis;
                }
                if (depth <= 0)
                    break;
            }
            // Only a wing catches the end of a wall or a gatepost: it brushes past instead of stopping dead.
            const double way = abs(q.v) > 1. ? sign(q.v) : q.gear < 0 ? -1. : 1.;
            if (nature.on && depth > 0. && dot(normal, forward) * way < -.55) {
                const double gap = dot(side, delta);
                const double wing = width + o.half.x * abs(dot(side, x)) + o.half.z * abs(dot(side, z)) - abs(gap);
                // Pushing on at a standstill it creeps off the end sideways, there is no need to back out.
                if (wing >= .62 && wing < 2.6 && abs(q.v) < 2. && q.throttle > .3) {
                    const auto n = road.at(q.s);
                    const bool verge = abs(q.u) > n.hw - 2.4 && abs(q.u) < n.hw + 3.;
                    const double in = side.x * n.hz - side.z * n.hx; // towards the middle of the road from its right
                    const V off = side * (.009 * (verge ? sign(in * q.u) : gap < 0 ? -1. : 1.));
                    q.x += off.x, q.z += off.z;
                }
                if (wing < .62) {
                    if (this->face.left <= 0. && abs(q.v) > 2.) q.v *= 1. - .3 * wing, hit = max(hit, clip(abs(q.v) * wing / 22.));
                    depth = wing, normal = gap < 0 ? -side : side;
                }
            }
        }
        if (depth > 0. && cutRock(o))
            depth = rockContact(o, V(q.x, floor, q.z) + middle, forward, side, half, width, normal);
        if (o.buffer == WildSurvey::buffer && o.kind == "rock") {
            if (depth > 0. && o.first < 3 * WildSurvey::block)
                depth = cliffContact(world.wild, o, V(q.x, floor, q.z) + middle, forward, side, half, width, normal);
            depth = min(depth, .25); // pressed out over a few steps, never thrown
        }
        if (depth <= 0)
            continue;
        auto edge = [&](V axis, double radius) {
            double k = dot(axis, normal);
            return abs(k) < .035 ? clip(-dot(axis, delta), -radius, radius) : -copysign(radius, k);
        };
        V arm = middle + forward * edge(forward, half) + side * edge(side, width);
        if (fitting)
            arm = V(contact.x - q.x, 0., contact.z - q.z);
        double lever = arm.x * normal.z - arm.z * normal.x;
        double speed = -dot(forward * q.v + side * q.vy, normal) - q.r * lever;
        // At a dead stop each impact is tiny. Integrate only the normal
        // impulse above static resistance while actually driving into a prop.
        if (q.coupled && abs(speed) <= .35 && q.throttle > .05 && q.clutch < .97 &&
            q.gear != Car::neutral && q.brake < .1 && q.lock < .1 &&
            (o.kind == "lounger" || o.kind == "chair" || o.kind == "parasol" || (nature.on && o.energy < 9000. && q.throttle > .35))) {
            double impulse = max(0., speed) * q.impactMass / (1. + lever * lever / q.yawRadius2);
            // A chair wedged between the sill and another object may have no
            // approach velocity at all. Count the compression beyond 5 cm.
            double squeeze = 6000. * max(0., depth - .05);
            double resistance = o.kind == "parasol" ? 300. : 90.;
            double push = impulse + (squeeze - resistance) * stepTime;
            if (push > 0.) {
                auto& b = farm.impacts[id];
                b.damage += min(8. * stepTime, push / 55.);
                if (b.broken()) {
                    farm.fracture(id, -normal, V(q.x, floor + .22, q.z) + arm, 1.4);
                    continue;
                }
            }
        }
        if (nature.on && speed > .6 && o.kind == "rock" && o.buffer == WildSurvey::buffer && o.first >= 2 * WildSurvey::block && o.first < 3 * WildSurvey::block) {
            // A loose block gives way once the car carries enough. What belongs to the mountain does not.
            const auto& plant = world.wild.stands[WildSurvey::Rocks].data[o.first - 2 * WildSurvey::block];
            const string& name = world.wild.bodies[plant.kind()].name;
            const bool wood = name == "log" || name == "stump";
            const double weight = (wood ? 800. : 2500.) * 4.6 * o.half.x * o.half.y * o.half.z;
            if (name != "stump" && !name.starts_with("crag") && !name.starts_with("cliff") && !name.starts_with("face") && weight < 4200. && speed * q.impactMass > weight * .55) {
                const double give = 1.10 * speed / (1. / q.impactMass + lever * lever / (q.yawRadius2 * q.impactMass) + 1. / weight), kick = give / q.impactMass;
                const_cast<Traffic&>(traffic).slope.wake(o.first, id, o.source, o.centre, o.half, plant.yaw(), weight, -normal * (give / weight) + up * min(2.4, .05 * give / weight + .02 * speed));
                q.v += kick * dot(normal, forward), q.vy += kick * dot(normal, side), q.r = clip(q.r + kick * lever / q.yawRadius2, -3., 3.);
                q.shake = max(q.shake, clip(kick * .10)), hit = max(hit, clip(kick / 12.));
                if (q.sferza && kick > .4) bodywork.strike(q, normal, arm, kick, road);
                if (kick > .4) blow(normal, arm, kick * 1.6, max(o.half.x, o.half.z));
                continue;
            }
        }
        if (speed > .35 && o.energy < 1e12) {
            auto& b = farm.impacts[id];
            double effective = q.impactMass / (1. + lever * lever / q.yawRadius2);
            double energy = .5 * effective * speed * speed;
            double remaining = o.energy * (1. - b.damage);
            const bool trunk = o.kind=="tree" && o.buffer==WildSurvey::buffer;
            // The first work crushes the bark. Only a distinct, sufficiently
            // fast normal strike can sever the last load-bearing fibres.
            // Resting contact must not bypass the hit cooldown.
            const double shear = trunk ? clip(3.6 + 14.*o.half.x, 4., 10.) : 0.;
            if (energy >= remaining && (!trunk || (speed>=shear && b.delay<=0.))) {
                V point = fitting ? contact : V(q.x, floor + (trunk ? .46 : .22), q.z) + arm;
                if (trunk) shakeCrown(traffic,o,-normal*speed,b.damage,1.);
                farm.fracture(id, -normal, point, speed);
                if (o.kind == "lamp") {
                    auto& arc = farm.falling.at(id);
                    arc.bumper = true;
                    // Only a fraction of the work at the mounting is
                    // transmitted to the post as rotational energy.
                    b.spin = max(b.spin, min(.27 * speed, sqrt(.16 * remaining / arc.inertia)));
                }
                double residual = sqrt(max(0., speed * speed - 2. * remaining / effective));
                if (trunk) {
                    // The sheared butt is still coupled to the car for the
                    // first part of the fall. Split residual momentum by
                    // the mass of the lower moving section, not the crown.
                    const double mass = 685.*pi*o.half.x*o.half.x*min(5.5, o.half.y);
                    residual *= effective/(effective+mass);
                    b.strongest=max(b.strongest,energy);
                    b.velocity = -normal*residual;
                    auto& arc=farm.falling.at(id);
                    arc.bumper=true;
                    b.spin=min(b.spin,sqrt(.42*remaining/max(1.,arc.inertia)));
                }
                double loss = speed - residual;
                double impulse = loss * effective / q.impactMass;
                q.v += impulse * dot(normal, forward);
                q.vy += impulse * dot(normal, side);
                q.r = clip(q.r + impulse * lever / q.yawRadius2, -3., 3.);
                q.shake = max(q.shake, clip(impulse * .135));
                hit = max(hit, clip(impulse / 12.));
                if (q.sferza)
                    bodywork.strike(q, normal, arm, impulse, road);
                blow(normal, arm, impulse * 2., max(o.half.x, o.half.z));
                continue;
            }
            if (b.delay <= 0) {
                farm.wake(id, b);
                if (energy > b.strongest) {
                    b.strongest = energy;
                    b.axis = normalize(cross(up, -normal));
                    b.strike = fitting ? contact : V(q.x, floor + .39, q.z) + arm;
                    farm.source = b.strike;
                    if (o.kind == "stake" || o.kind == "fence" || o.kind == "vinepost")
                        farm.knock = max(farm.knock, clip(speed * .14, .07, .42));
                }
                if (trunk) {
                    const double prior=b.damage;
                    const double share=energy/o.energy;
                    // Small taps scuff the bark but cannot grind a sound
                    // trunk to dust by leaning on the throttle.
                    const double limit=mix(.045,.985,smooth(1.4,shear,speed));
                    b.damage=max(prior,min(limit,prior+share));
                    if (b.damage>prior && speed>1.5) {
                        farm.shedBark(id,b,speed,b.damage-prior);
                        shakeCrown(traffic,o,-normal*speed,prior,b.damage);
                    }
                } else b.damage += energy / o.energy;
                b.delay = .22;
            }
        }
        if (nature.on && o.buffer == WildSurvey::buffer && o.first >= 3 * WildSurvey::block && speed > 11.) {
            // Masonry of the map: a parapet falls to a hard blow, and the front of a house gets a hole the nose fits into.
            const int box = o.first - 3 * WildSurvey::block, weak = world.wild.weakness(box);
            const bool house = !weak && o.half.y > 2.2 && min(o.half.x, o.half.z) > 2.2 && max(o.half.x, o.half.z) < 14.;
            auto& lom = const_cast<Traffic&>(traffic).lom;
            // A parapet takes work to break. Sliding along it, touching a joint
            // or swinging a bumper across it does not carry the car through it.
            const double into = max(0., -dot(forward * q.v + side * q.vy, normal));
            const double strike = min(speed, into);
            const double section = clamp(2. * o.half.z / .44, .7, 1.5) * clamp(o.half.y / .62, .75, 1.35);
            const double work = 255000. * section;
            const double normalEnergy = .5 * q.impactMass * strike * strike;
            const bool breaks = weak == 6 && strike > 14. && normalEnergy > work;
            if (breaks || (house && lom.breached[box] < 4)) {
                ++lom.breached[box];
                const V point = V(q.x, floor + .4, q.z) + arm;
                lom.breach(point, normal, atan2(o.sine, o.cosine), speed, house ? Lom::Wall : Lom::Block, house ? .5 : 2. * min(o.half.x, o.half.z), house ? 2.3 : 1.2);
                if (weak == 6) {
                    // The rest of the parapet stands on either side of the gap.
                    auto& all = const_cast<vector<Road::Landscape::Object>&>(world.objects);
                    const V along(o.cosine, 0., -o.sine);
                    const double u = clip(dot(point - o.centre, along), -o.half.x, o.half.x), wide = clip(.95 + .03 * speed, 1.1, 2.);
                    const double a = max(0., (u - wide) + o.half.x), b = max(0., o.half.x - (u + wide));
                    auto left = o, right = o;
                    left.half.x = max(.02, a * .5), left.centre = o.centre + along * (-o.half.x + a * .5);
                    right.half.x = max(.02, b * .5), right.centre = o.centre + along * (o.half.x - b * .5);
                    if (a < .3) left.centre.y -= 400.;
                    if (b < .3) right.centre.y -= 400.;
                    const int more = int(all.size());
                    for (auto& [key, list] : const_cast<unordered_map<int, vector<int>>&>(world.cells)) if (find(list.begin(), list.end(), id) != list.end()) list.push_back(more);
                    all[id] = left, all.push_back(right);
                    // Spend the fracture energy first. A small share of the residual
                    // goes into accelerating the loose stone. Preserve tangential speed.
                    const double lost = strike - .85 * sqrt(2. * (normalEnergy - work) / q.impactMass);
                    q.v += lost * dot(normal, forward), q.vy += lost * dot(normal, side);
                    hit = max(hit, .6), q.shake = max(q.shake, .7);
                    blow(normal, arm, lost, 1.2);
                    return max(rub, .6); // the lists have changed: go on in the next step
                }
            }
        }
        blunt = max(o.half.x, o.half.z) > .75 ? 9. : max(o.half.x, o.half.z);
        rub = max(rub, meet(arm.x, arm.z, normal.x, normal.z, depth * 1.8));
        blunt = 9.;
        face.id = id;
    }
    return rub;
}

// Mesh cells are shared by the main view and reflections. Update only touched
// ranges and restore the immutable asset bytes for the film or a fresh run.
void Scene::damage(const Farm& world, bool live) {
    vegetation(world, live);
    if (live && damageSource == &world && damageRevision == world.damageRevision)
        return;
    damageSource = live ? &world : nullptr;
    damageRevision = world.damageRevision;
    for (int buffer : displacedBuffers)
        displaced[buffer].clear();
    displacedBuffers.clear();
    auto include = [&](int buffer, V at, double radius) {
        auto& bounds = displaced[buffer];
        if (bounds.empty())
            displacedBuffers.push_back(buffer);
        bounds.emplace_back(at,radius);
    };
    // Boulders and masonry of the mountains take a knock without moving. They have no recorded vertices to edit.
    auto rooted = [](const Road::Landscape::Object& o) { return o.buffer == WildSurvey::buffer && o.kind != "tree"; };
    vector<glm::vec2> material;
    auto crack = [&](const Road::Landscape::Object& o, const Farm::Blow* hit) {
        if (!o.stone() || o.kind == "pot")
            return;
        auto it = road.world.surfaces.find(o.buffer);
        if (it == road.world.surfaces.end())
            return;
        const auto& info = it->second;
        if (size_t(o.first) + o.count > info.count)
            throw runtime_error("Stone material range");
        const float* src = info.data + size_t(o.first) * 2;
        if (!hit) {
            gpu.queue.WriteBuffer(gpu.buffers[info.buffer], size_t(o.first) * 8, src, size_t(o.count) * 8);
            return;
        }
        // Attribute x keeps the material id and a signed offset along
        // the contact plane. Y carries the damage step and local height.
        material.resize(o.count);
        double step = round(hit->damage * 48.) * 32.;
        // The material flag is interpolated. Change whole panels only,
        // including their reveals, without touching a perpendicular wall.
        const auto* plan = o.overhead() ? &road.world.storeys.at(o.building) : nullptr;
        int side = -1, offset = 0, end = 0;
        bool exposed = true;
        if (plan) {
            const auto& top = road.world.objects[road.world.upper[o.building].front()];
            offset = o.first - top.first;
            V across(top.cosine, 0., -top.sine), face(top.sine, 0., top.cosine);
            V d = hit->strike - top.centre;
            side = abs(dot(across, hit->axis)) > .5 ? (dot(face, d) >= 0. ? 0 : 3)
                                                    : (dot(across, d) >= 0. ? 1 : 2);
        }
        for (int i = 0; i < o.count; ++i) {
            if (plan && i == end) {
                const auto& runs = plan->runs;
                auto run = upper_bound(runs.begin(), runs.end(), offset + i,
                                       [](int vertex, const auto& r) { return vertex < r[0]; });
                exposed = plan->panels.at(prev(run)->at(1)).side == side;
                end = run == runs.end() ? o.count : (*run)[0] - offset;
            }
            float m = src[2 * i];
            material[i] = {m, src[2 * i + 1]};
            if (!exposed || (m != 0 && m != 5 && m != 14 && m != 16 && m != 17))
                continue;
            const float* v = o.source + 3 * i;
            V delta = V(v[0], v[1], v[2]) - hit->strike;
            material[i] =
                glm::vec2(m + 32. + clip(dot(delta, hit->axis), -7., 7.) / 16., step + clip(delta.y, -15., 15.));
        }
        gpu.queue.WriteBuffer(gpu.buffers[info.buffer], size_t(o.first) * 8, material.data(), material.size() * 8);
    };
    for (auto it = shownDamage.begin(); it != shownDamage.end();) {
        if (live && world.impacts.contains(it->first)) {
            ++it;
            continue;
        }
        auto& o = road.world.objects[it->first];
        if (rooted(o)) {
            it = shownDamage.erase(it);
            continue;
        }
        crack(o, nullptr);
        if (o.overhead() || o.kind == "lamp" || o.segmented() || o.cargo >= 0 ||
            (o.movable() && !o.instanced() && road.world.surfaces.contains(o.buffer))) {
            const auto& s = road.world.surfaces.at(o.buffer);
            if (o.kind == "lamp")
                gpu.queue.WriteBuffer(gpu.buffers[s.buffer], size_t(o.first) * 8,
                                      s.data + size_t(o.first) * 2, size_t(o.count) * 8);
            gpu.queue.WriteBuffer(gpu.buffers[s.normalBuffer], size_t(o.first) * 4,
                                  s.normals + size_t(o.first) * 4, size_t(o.count) * 4);
        }
        shadowDirty = true;
        size_t stride = o.instanced() ? 64 : 12;
        if (o.wheels)
            gpu.queue.WriteBuffer(gpu.buffers[o.wheelBuffer], size_t(o.first) * 128, o.wheels, 128);
        if (o.kind != "tree" || !wild->pose(o.buffer, o.first, o.source, nullptr))
            gpu.queue.WriteBuffer(gpu.buffers[o.buffer], stride * o.first, o.source, stride * o.count);
        it = shownDamage.erase(it);
    }
    if (!live)
        return;
    vector<glm::vec3> vertices;
    vector<array<int8_t,4>> normals;
    for (auto& [id, b] : world.impacts) {
        const auto& o = road.world.objects[id];
        if (rooted(o)) continue;
        if (b.broken()) {
            if (b.detached)
                include(o.wheelBuffer,b.wheelPos,.23);
            if (o.segmented()) {
                for (const auto& piece : world.shops.at(id).parts)
                    include(o.buffer,piece.pos,.5*length(piece.size));
            } else if (o.movable() || (o.cargo >= 0 && !world.cargo[o.cargo].body.crushed))
                include(o.buffer,b.base,length(o.half));
        }
        double version = b.damage + (o.stone() ? 0. : b.age);
        if (o.overhead() && b.broken()) {
            auto building = world.collapsing.find(o.building);
            bool visible = building != world.collapsing.end() &&
                           any_of(building->second.begin(), building->second.end(),
                                  [&](const Farm::Section& part) { return part.finish > b.age; });
            // Keep the dust alive without uploading a vanished building.
            version += visible ? b.age : 4.;
        }
        if (o.cargo >= 0)
            version += double(world.cargo[o.cargo].revision) * 2.;
        if (b.broken() && world.shops.contains(id))
            version += world.shops.at(id).revision * 8.;
        // Negative revisions identify moving meshes covered by the local
        // shadow pass. Publish the settled transform once to the district.
        bool local = b.broken() && ((b.moving && !o.instanced() && o.movable()) ||
                                    (o.cargo >= 0 && !world.cargo[o.cargo].body.asleep) ||
                                    (o.segmented() && world.shops.at(id).quiet < .42));
        if (local)
            version = -version;
        auto previous = shownDamage.find(id);
        if (previous != shownDamage.end() && previous->second == version)
            continue;
        bool updateDistrict = !local || previous == shownDamage.end() || previous->second >= 0.;
        bool firstBreak = previous == shownDamage.end() || previous->second < 1.;
        shownDamage[id] = version;
        if (b.strongest > 0. && b.damage > .025 && !b.broken())
            crack(o, &b);
        if (updateDistrict && o.kind != "pool" && o.kind != "gravel" &&
            (o.kind != "deck" || b.unsupported != 0. || b.broken()))
            shadowDirty = true;
        V pivot = o.centre - up * o.half.y;
        if (o.fitting() || (b.broken() && o.segmented())) {
            world.fittingMesh(id, vertices, normals);
            auto buffer = road.world.surfaces.at(o.buffer).normalBuffer;
            gpu.queue.WriteBuffer(gpu.buffers[o.buffer], size_t(o.first) * 12, vertices.data(), size_t(o.count) * 12);
            gpu.queue.WriteBuffer(gpu.buffers[buffer], size_t(o.first) * 4, normals.data(), size_t(o.count) * 4);
            continue;
        }
        if (o.overhead() && b.broken()) {
            // The facade details share the very same transform as their
            // backing wall even when a ground-floor bay splits the batch.
            const auto& runs = road.world.storeys.at(o.building).runs;
            int offset = o.first - road.world.objects[road.world.upper[o.building].front()].first;
            const auto& s = road.world.surfaces.at(o.buffer);
            auto building = world.collapsing.find(o.building);
            auto run = upper_bound(runs.begin(), runs.end(), offset,
                                   [](int vertex, const auto& r) { return vertex < r[0]; });
            vertices.resize(o.count);
            normals.resize(o.count);
            const auto* src = s.normals + size_t(o.first) * 4;
            memcpy(normals.data(), src, o.count * 4);
            if (firstBreak) {
                material.resize(o.count);
                memcpy(material.data(), s.data + size_t(o.first) * 2, o.count * 8);
            }
            for (int i = 0; i < o.count;) {
                int index = prev(run)->at(1);
                int end = run == runs.end() ? o.count : min(o.count, (*run)[0] - offset);
                if (run != runs.end())
                    ++run;
                const Farm::Section* section = building == world.collapsing.end() ? nullptr : &building->second.at(index);
                if (!section || b.age >= section->finish) {
                    fill(vertices.begin() + i, vertices.begin() + end, glm::vec3(b.base));
                    i = end;
                    continue;
                }
                M pose = section->pose(b.age);
                glm::dmat3 basis(pose);
                // Encode the failing joint once in the original wall frame.
                // The fissure must turn with the plaster, not slide over it.
                double edge = copysign(.89 * section->half, section->roll);
                double corner = .38 + 7.9 * abs(section->roll);
                for (; i < end; ++i) {
                    const auto* v = o.source + 3 * i;
                    if (firstBreak && section->side < 4 && material[i].x == 0.f) {
                        V delta = V(v[0],v[1],v[2]) - section->pivot;
                        double across = dot(delta, section->axis) - edge;
                        material[i] = glm::vec2(32. + clip(across, -7., 7.) / 16.,
                                               44. * 32. + clip(delta.y - corner, -15., 15.));
                    }
                    V p = V(pose * glm::dvec4(v[0],v[1],v[2],1.));
                    // Keep the original surface rigid down to contact.
                    // Flattening individual vertices imprints windows on the pavement.
                    vertices[i] = glm::vec3(p);
                    auto& n = normals[i];
                    V normal = basis * V(n[0], n[1], n[2]);
                    for (int k = 0; k < 3; ++k)
                        n[k] = int8_t(lround(clip(normal[k], -127., 127.)));
                }
            }
            gpu.queue.WriteBuffer(gpu.buffers[o.buffer], size_t(o.first) * 12, vertices.data(), o.count * 12);
            gpu.queue.WriteBuffer(gpu.buffers[s.normalBuffer], size_t(o.first) * 4, normals.data(), o.count * 4);
            if (firstBreak)
                gpu.queue.WriteBuffer(gpu.buffers[s.buffer], size_t(o.first) * 8, material.data(), o.count * 8);
            continue;
        }
        double tilt = b.broken() ? b.tilt : b.damage * (o.kind == "tree" ? .062 : o.kind == "masonry" ? .006 : o.stone() ? .042 : .34);
        if (o.overhead())
            tilt = 0.;
        auto rotation = glm::angleAxis(tilt, b.axis);
        if (o.cargo >= 0) {
            const auto& load = world.cargo[o.cargo];
            rotation = load.body.rotation * glm::conjugate(load.initial);
        }
        if (o.wheels) {
            auto pivotPoint = b.broken() ? o.centre : pivot;
            auto end = b.broken() ? b.base : pivot;
            M moved = glm::translate(M(1.), end) * glm::mat4_cast(rotation) * glm::translate(M(1.), -pivotPoint);
            glm::mat4 body = moved * M(glm::make_mat4(o.source));
            glm::mat4 wheel[2] = {moved * M(glm::make_mat4(o.wheels)), moved * M(glm::make_mat4(o.wheels + 16))};
            if (b.detached) {
                wheel[0] = glm::translate(M(1.), b.wheelPos) * M(b.wheelFrame()) * rz(-b.wheelTurn);
            }
            gpu.queue.WriteBuffer(gpu.buffers[o.buffer], size_t(o.first) * 64, glm::value_ptr(body), 64);
            gpu.queue.WriteBuffer(gpu.buffers[o.wheelBuffer], size_t(o.first) * 128, wheel, 128);
        } else if (o.kind == "tree") {
            const double cut = clip(b.strike.y-pivot.y, .26, min(1.1,o.half.y));
            const bool mapped=o.buffer==WildSurvey::buffer;
            const glm::vec4 wound(mapped ? b.damage : 0.,o.half.x,cut,atan2(-b.axis.x,b.axis.z));
            if (b.broken()) {
                if(mapped) pivot.y += cut;
                else pivot=b.base;
            }
            const V centre=b.broken() ? b.base : pivot;
            glm::mat4 matrix = glm::translate(M(1.), centre + up * b.lift) * glm::mat4_cast(rotation) *
                               glm::translate(M(1.), -pivot) * M(glm::make_mat4(o.source));
            if (!wild->pose(o.buffer, o.first, o.source, glm::value_ptr(matrix),wound))
                gpu.queue.WriteBuffer(gpu.buffers[o.buffer], size_t(o.first) * 64, glm::value_ptr(matrix), 64);
        } else {
            vertices.resize(o.count);
            bool post = o.kind == "lamp";
            bool loose = b.broken() && !o.topples();
            V lift = o.topples() ? up * b.lift : V(0.);
            if (o.topples() && b.broken())
                pivot = b.base;
            if (post && b.broken() && firstBreak) {
                // Disconnect both the emitter and the glowing glass.
                // Restore the original material when leaving the live world.
                const auto& s = road.world.surfaces.at(o.buffer);
                material.resize(o.count);
                memcpy(material.data(), s.data + size_t(o.first) * 2, size_t(o.count) * 8);
                for (auto& m : material)
                    if (m.x == 8.f)
                        m.x = 6.f;
                gpu.queue.WriteBuffer(gpu.buffers[s.buffer], size_t(o.first) * 8, material.data(), size_t(o.count) * 8);
            }
            bool scattered = b.broken() && world.shops.contains(id);
            // A cafe table and a potted lemon keep a rigid base. Only
            // the trailing cups, bottles or fruit use individual poses.
            int rigidCount = scattered ? road.world.wares.at(id).front().first : o.count;
            for (int i = 0; i < rigidCount; ++i) {
                auto a = o.source + 3 * i;
                V p(a[0], a[1], a[2]);
                if (o.kind == "pool") {
                    if (b.pressure <= 0.)
                        p = o.centre;
                    else
                        p.y += b.pressure - b.lift;
                } else if (o.jetty() && b.broken())
                    p = o.centre;
                else if (o.kind == "deck")
                    p.y += b.lift + b.tilt * (p.x - o.centre.x);
                else if (o.stone() && b.broken())
                    p = o.centre;
                else if (loose)
                    p = b.base + rotation * (p - o.centre);
                else {
                    if (post && b.broken())
                        p.y = max(p.y, pivot.y - .075);
                    p = pivot + rotation * (p - pivot) + lift;
                }
                vertices[i] = glm::vec3(p);
            }
            if (scattered)
                world.marketVertices(id, vertices);
            if (post || (loose && rigidCount && (o.movable() || o.cargo >= 0) && road.world.surfaces.contains(o.buffer))) {
                const auto& s = road.world.surfaces.at(o.buffer);
                normals.resize(rigidCount);
                memcpy(normals.data(), s.normals + size_t(o.first) * 4, rigidCount * 4);
                auto basis = glm::mat3_cast(rotation);
                for (auto& n : normals) {
                    V normal = basis * V(n[0], n[1], n[2]);
                    for (int k = 0; k < 3; ++k)
                        n[k] = int8_t(lround(clip(normal[k], -127., 127.)));
                }
                gpu.queue.WriteBuffer(gpu.buffers[s.normalBuffer], size_t(o.first) * 4, normals.data(), rigidCount * 4);
            }
            gpu.queue.WriteBuffer(gpu.buffers[o.buffer], size_t(o.first) * 12, vertices.data(),
                                  size_t(o.count) * 12);
        }
    }
}

} // namespace coast
