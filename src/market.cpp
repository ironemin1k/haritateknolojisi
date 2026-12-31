#include "game.h"
namespace coast {
namespace {
using Part = Road::Landscape::Part;
using Q = Farm::Q;
const V up(0, 1, 0);
V vertex(const Road::Landscape::Object& o, int index) {
    auto p = o.source + 3 * index;
    return {p[0], p[1], p[2]};
}
// Eight cloth stripes, five roof panels and the hanging valance. Opposite
// faces share nodes even though they have separate colours and normals.
int nodeIndex(int vertex) {
    static constexpr int corner[]{0, 9, 10, 1, 1, 10, 9, 0};
    int face = vertex / 8;
    return (face / 8) * 9 + face % 8 + corner[vertex % 8];
}
} // namespace
void Road::Landscape::loadWares(int id, const Json& data) {
    const auto& o = objects[id];
    auto& parts = wares[id];
    auto axes = o.partBasis();
    int end = 0;
    for (const auto& entry : data) {
        string name = entry.at(0);
        int first = entry.at(1), count = entry.at(2);
        if (count <= 0 || first < end || first > o.count - count || ((o.kind == "stall" || end) && first != end))
            throw runtime_error("Market mesh range");
        end = first + count;
        auto kind = name == "post"        ? Part::Post
                    : name == "bar"       ? Part::Bar
                    : name == "plate"     ? Part::Plate
                    : name == "cup"       ? Part::Cup
                    : name == "limestone" ? Part::Limestone
                    : name == "bottle"    ? Part::Bottle
                    : name == "timber"    ? Part::Board
                    : name == "canvas"    ? Part::Cloth
                                          : Part::Fruit;
        if (kind == Part::Cloth && count != 8 * 8 * 6)
            throw runtime_error("Canopy topology");
        if ((kind == Part::Cup || kind == Part::Bottle) && count % 40)
            throw runtime_error("Crockery profile");
        V lo(1e6), hi(-1e6);
        for (int i = first; i < end; ++i) {
            V local = glm::conjugate(axes) * (vertex(o, i) - o.centre);
            lo = glm::min(lo, local);
            hi = glm::max(hi, local);
        }
        if (o.kind == "fence" && entry.size() > 3) {
            // Matching splinters interlock. Use the nominal split for mass
            // and contact so the two boards do not launch each other.
            double run = entry.at(3);
            if (!(run > 0. && run <= hi.x - lo.x + .001))
                throw runtime_error("Invalid fence split");
            if (parts.size() % 2 == 0)
                hi.x = lo.x + run;
            else
                lo.x = hi.x - run;
        }
        parts.push_back({kind, first, count, o.centre + axes * ((lo + hi) * .5), glm::max(hi - lo, V(.012))});
    }
    if (end != o.count)
        throw runtime_error("Incomplete market geometry");
    if (o.fitting() && (parts.front().first || parts.size() != (o.kind == "sign" ? 2 : 3) ||
                        !all_of(parts.begin(), parts.end(), [](const auto& p) { return p.metal(); })))
        throw runtime_error("Road fitting joints");
}

void Farm::scatterWares(int id, V dir, V point, double speed) {
    auto& shop = shops[id];
    const auto& item = road.world.objects[id];
    const auto& parts = road.world.wares.at(id);
    const Q axes = item.partBasis();
    shop.lo = shop.hi = item.centre;
    shop.parts.reserve(parts.size());
    source = point;
    if (item.kind == "coping")
        stoneHit = max(stoneHit, clip(.24 + speed * .032));
    else if (item.boards() || item.cargo >= 0)
        snap = max(snap, clip(.32 + speed * .037));
    else
        knock = max(knock, clip(.18 + speed * .031));
    V across(-dir.z, 0, dir.x);
    unsigned seed = unsigned(id + 1) * 811u;
    auto rnd = [&]() {
        seed = seed * 1664525u + 1013904223u;
        return double(seed >> 8) / 16777216.;
    };
    for (int i = 0; i < int(parts.size()); ++i) {
        const auto& part = parts[i];
        if (part.kind == Part::Cloth) {
            auto& mesh = shop.canopy;
            mesh.resize(63);
            for (int j = 0; j < part.count; ++j)
                mesh[nodeIndex(j)].p = vertex(item, part.first + j);
            for (int j = 0; j < 63; ++j) {
                auto& v = mesh[j];
                V velocity =
                    dir * (min(6., speed * .25) * (.7 + .5 * rnd())) + up * (rnd() - .4) + across * (rnd() - .5);
                v.prev = v.p - velocity * stepTime;
                auto edge = [&](int k) { shop.seams.push_back({j, k, length(v.p - mesh[k].p)}); };
                if (j % 9 != 8)
                    edge(j + 1);
                if (j < 54) {
                    edge(j + 9);
                    if (j % 9 != 8)
                        edge(j + 10);
                    if (j % 9 != 0)
                        edge(j + 8);
                }
            }
            continue;
        }
        if (part.metal()) {
            if (part.kind == Part::Bar)
                cacheBar(id, i, shop);
            const auto& hit = impacts.at(id);
            V foot = item.centre - up * item.half.y;
            auto lean = glm::angleAxis(item.kind == "sign" ? hit.tilt : 0., hit.axis);
            V centre = foot + lean * (part.centre - foot);
            V arm = point - centre;
            // The struck bar takes most of the impulse. The more distant
            // sockets peel away slower and off-centre hits impart spin.
            V local = glm::conjugate(lean * axes) * arm;
            V grip = (lean * axes) * glm::clamp(local, part.size * -.5, part.size * .5);
            double reach = length(arm - grip), mass = part.weight();
            double kick = min(18., speed * .72) * 11. / (5. + mass) / (1. + 1.75 * reach);
            V velocity = dir * kick + up * (.24 + kick * .14);
            V spin = cross(grip, dir * kick) / max(.025, dot(part.size, part.size) / 12.);
            spin += cross(up, dir) * (part.kind == Part::Plate ? -3.1 : 2.3);
            if (length(spin) > 15.)
                spin *= 15. / length(spin);
            shop.parts.push_back({centre, velocity, spin, part.size, lean * axes, i, false, false, 0.});
            continue;
        }
        bool fruit = part.kind == Part::Fruit, board = part.kind == Part::Board;
        if (part.kind == Part::Limestone) {
            // Nearest pieces leave the bed first. Glancing blows carry
            // grit along the edge, not straight up into the chassis.
            V d = part.centre - point;
            double weight = 1. / (1. + 2.8 * dot(d, d));
            double kick = min(9., speed * .39) * weight;
            V velocity = dir * (kick * (.7 + .28 * rnd())) + across * (dot(across, d) * kick * .68) +
                         up * (.24 + (.16 + .19 * rnd()) * kick);
            V spin = (across * (rnd() - .5) + up * (rnd() - .5) + dir * (rnd() - .5)) * min(13., kick * 2.);
            // Adjacent sloping cut faces share overlapping bounding
            // boxes. Use an inscribed contact volume for the loose shards.
            shop.parts.push_back(
                {part.centre, velocity, spin, part.size * V(.77, .92, .77), axes, i, false, false, 0.});
            continue;
        }
        double close = 1. / (1. + .31 * length(part.centre - point));
        double launch = min(board ? 7.5 : 12., speed * close * (board ? .51 : .74));
        double side = clip(dot(part.centre - point, across), -1., 1.);
        V velocity = dir * (launch * (.43 + .58 * rnd())) + across * (launch * (side * .42 + .38 * (rnd() - .5))) +
                     up * ((.29 + .41 * launch) * (.39 + .67 * rnd()));
        V spin = normalize(V(rnd() - .5, rnd() - .5, rnd() + .01)) * min(board ? 8. : 25., 1. + launch * 2.7);
        V size = fruit ? V(item.kind == "lemon" ? .645 : 1.04) : part.size;
        shop.parts.push_back({part.centre, velocity, spin, size, axes, i, fruit, false, 0.});
    }
}
// Sample only cells reached by the scattered objects. Reusing the local
// height field avoids a full nearest-road search per fruit on every tick.
namespace {
struct Floor {
    double y;
    V normal;
};
Floor sample(Farm::Shop& shop, const Road& road, V p) {
    double x = p.x * 2., z = p.z * 2.;
    int a = int(floor(x)), b = int(floor(z));
    x -= a;
    z -= b;
    auto read = [&](int u, int v) {
        uint64_t key = (uint64_t(uint32_t(u)) << 32) | uint32_t(v);
        auto found = shop.heights.find(key);
        if (found != shop.heights.end())
            return found->second;
        double y = road.ground(u * .5, v * .5);
        if (shop.heights.size() < 4096)
            shop.heights.emplace(key, y);
        return y;
    };
    double h00 = read(a, b), h10 = read(a + 1, b), h01 = read(a, b + 1), h11 = read(a + 1, b + 1);
    double dx = mix(h10 - h00, h11 - h01, z), dz = mix(h01 - h00, h11 - h10, x);
    return {mix(mix(h00, h10, x), mix(h01, h11, x), z),
            normalize(V(clip(-2. * dx, -1., 1.), 1., clip(-2. * dz, -1., 1.)))};
}
struct BodyContact {
    const Car& c;
    V centre, front, side, velocity;
    BodyContact(const Car& q, const Road& road)
        : c(q), centre(q.x, q.ride.active ? q.ride.y : road.ground(q.x, q.z), q.z), front(cos(q.h), 0, sin(q.h)),
          side(-front.z, 0, front.x), velocity(front * q.v + side * q.vy) {}
    bool tyre(V p) const {
        V d = p - centre;
        double x = dot(front, d), z = dot(side, d);
        int w = (x > 0 ? 0 : 2) + (z > 0);
        double height = d.y - c.ride.pitch * x - c.ride.bank * z;
        if (c.ride.airborne() || c.ride.load[w] < .04 || height < -.14 || height > .29)
            return false;
        double a = w < 2 ? c.steer : 0.;
        x -= c.axle(w);
        z -= c.trackOffset(w);
        return abs(x * cos(a) + z * sin(a)) < .26 && abs(z * cos(a) - x * sin(a)) < .194;
    }
    // Resolve the long lever at each end of a rail as well as its
    // centre. A glancing strike can turn it around a stationary end.
    double tips(Farm::Piece& b, V span, bool& tread) const {
        double peak = -1.;
        for (V arm : {span, -span}) {
            V at = b.pos + arm, v = b.velocity + cross(b.spin, arm);
            tread |= tyre(at);
            V before = v;
            double speed = push(at, v, .057);
            if (speed < 0.)
                continue;
            peak = max(peak, speed);
            V correction = at - b.pos - arm;
            b.pos += correction * .64;
            V impulse = (v - before) * .36;
            b.velocity += impulse;
            b.spin += cross(arm, impulse) * (1.75 / dot(arm, arm));
            double rate = length(b.spin);
            if (rate > 17.)
                b.spin *= 17. / rate;
        }
        return peak;
    }
    // Return closing speed and push the object out along the shallowest
    // contact. The bonnet is lower than the roof at either end.
    double push(V& p, V& v, double radius) const {
        V d = p - centre;
        double x = dot(front, d), z = dot(side, d);
        double a = (x > 0 ? c.nose() : c.tail()) + radius - abs(x), b = c.width() + radius - abs(z);
        if (min(a, b) <= 0.)
            return -1.;
        double y = d.y - c.ride.pitch * x - c.ride.bank * z, roof = .73 + .56 * smooth(1.68, .69, abs(x + .07));
        double above = roof + radius - y;
        if (above <= 0. || y + radius < .16)
            return -1.;
        V normal = above < min(a, b) ? up : a < b ? front * copysign(1., x) : side * copysign(1., z);
        p += normal * (min({a, b, above}) + .001);
        V speed = velocity + c.r * (side * x - front * z) + up * (c.ride.vy + c.ride.dp * x + c.ride.db * z);
        double strike = clip(dot(speed - v, normal), 0., 21.);
        v += normal * (1.11 * strike);
        if (normal.y > .5)
            v += (speed - v) * .085;
        return strike;
    }
};
// The car can open a wall while fruit is still in flight. Consult the
// live damage map only for the few stones overlapping this contact.
double masonry(const Farm& farm, V& p, V& v, double radius, double bounce) {
    const auto& world = farm.road.world;
    auto cell = world.cells.find(world.key(p.x, p.z));
    if (cell == world.cells.end())
        return 0.;
    double impact = 0.;
    for (int id : cell->second) {
        const auto& o = world.objects[id];
        V d = p - o.centre;
        if (abs(d.y) > o.half.y + radius || max(abs(d.x), abs(d.z)) > o.half.x + o.half.z + radius || !o.stone())
            continue;
        V x(o.cosine, 0, -o.sine), z(o.sine, 0, o.cosine);
        double u = dot(x, d), w = dot(z, d);
        double a = o.half.x + radius - abs(u), b = o.half.z + radius - abs(w);
        if (min(a, b) <= 0.)
            continue;
        auto hit = farm.impacts.find(id);
        if (hit != farm.impacts.end() && hit->second.broken())
            continue;
        double lift = o.half.y + radius - abs(d.y);
        V n = lift < min(a, b) ? up * copysign(1., d.y) : a < b ? x * copysign(1., u) : z * copysign(1., w);
        p += n * (min({a, b, lift}) + .0001);
        double speed = max(0., -dot(n, v));
        v += n * (speed * (1. + bounce));
        impact = max(impact, speed);
    }
    return impact;
}
void fabric(Farm::Shop& shop, const Farm& farm, const BodyContact& body, double dt) {
    auto& nodes = shop.canopy;
    for (auto& n : nodes) {
        // A roof strike can whip a loose seam away at vehicle speed. Apply
        // quadratic air drag to its Verlet displacement before integrating.
        V delta = n.p - n.prev;
        delta /= 1. + dt * 1.06 + .42 * length(delta);
        n.prev = n.p;
        n.p += delta - up * (9.81 * dt * dt);
        n.floor = sample(shop, farm.road, n.p).y + .016;
    }
    for (int pass = 0; pass < 5; ++pass) {
        for (auto& seam : shop.seams) {
            V& a = nodes[seam.a].p;
            V& b = nodes[seam.b].p;
            V d = b - a;
            double stretch = length(d);
            if (stretch < 1e-6)
                continue;
            V shift = d * ((stretch - seam.rest) / stretch * .42);
            a += shift;
            b -= shift;
        }
        for (auto& n : nodes) {
            V velocity = (n.p - n.prev) / dt;
            if (body.push(n.p, velocity, .036) >= 0.) {
                velocity *= min(1., 12. / max(.01, length(velocity)));
                n.prev = n.p - velocity * dt;
            }
            if (pass == 4) {
                masonry(farm, n.p, velocity, .022, 0.);
                n.prev = n.p - velocity * dt;
            }
            if (n.p.y < n.floor) {
                n.p.y = n.floor;
                n.prev = n.p - (n.p - n.prev) * .64;
                n.prev.y = n.floor;
            }
        }
    }
}
} // namespace
void Farm::marketStep(const Car& car, double dt) {
    BodyContact body(car, road);
    for (auto& [id, shop] : shops) {
        const auto& parts = road.world.wares.at(id);
        const bool cargoParts = road.world.objects[id].cargo >= 0;
        V nearest = glm::clamp(body.centre, shop.lo, shop.hi);
        bool close = length(nearest - body.centre) < 4.5;
        const bool segmented = road.world.objects[id].segmented();
        if (riverChanged && (segmented || cargoParts))
            for (auto& b : shop.parts)
                if (b.asleep && !b.crushed && wakesInWater(b)) {
                    b.asleep = false;
                    b.rest = shop.quiet = 0.;
                }
        if (shop.quiet > .42 && !close)
            continue;
        const bool rigid = segmented && car.coupled;
        shop.age += dt;
        bool changed = false, moving = false;
        auto include = [&](V p) {
            shop.lo = glm::min(shop.lo, p);
            shop.hi = glm::max(shop.hi, p);
        };
        for (auto& b : shop.parts) {
            if (b.crushed)
                continue;
            const auto& part = parts[b.owner];
            bool dish = part.kind == Part::Cup || part.kind == Part::Bottle;
            const bool stone = part.kind == Part::Limestone;
            double radius = b.fruit ? .076 * b.size.x : dish ? .045 : stone ? .14 : .055;
            // scatterLoose resolves both sides of a rigid contact.
            b.tyreDelay = max(0., b.tyreDelay - dt);
            b.travel = V(0.);
            bool tread = close && !rigid && body.tyre(b.pos);
            if (tread && b.fruit) {
                b.crushed = b.asleep = true;
                b.velocity = b.spin = V(0.);
                auto floor = sample(shop, road, b.pos);
                b.pos.y = floor.y + .014;
                b.rotation = Q(up, floor.normal);
                ++shop.crushed;
                changed = true;
                continue;
            }
            // A new fracture starts under the tyre. Let the wheel send
            // it out before the body can resolve a deep initial overlap.
            double strike = close && !rigid && (!stone || shop.age > .085) ? body.push(b.pos, b.velocity, radius) : -1.;
            V span(0.);
            bool longBoard = (part.kind == Part::Board || part.kind == Part::Post || part.kind == Part::Bar) &&
                             max(b.size.x, b.size.y) > .83;
            if (longBoard) {
                span = b.rotation *
                       (b.size.x > b.size.y ? V(.5 * b.size.x - .042, 0, 0) : V(0, .5 * b.size.y - .042, 0));
                if (close && !rigid)
                    strike = max(strike, body.tips(b, span, tread));
            }
            if (b.asleep && b.afloat && close && length(body.centre-b.pos)<4.5)
                b.asleep = false;
            if (b.asleep && strike < 0. && (!tread || (!dish && length(body.velocity) <= 1.)))
                continue;
            if (tread && stone && shop.age > .085 && length(body.velocity) > 1. && b.velocity.y < .1) {
                b.velocity += body.velocity * .22 + up * .63;
                b.spin += body.side * 4.;
            } else if (tread && !stone && !dish && length(body.velocity) > 1. && b.velocity.y < .1) {
                b.velocity += up * 1.28 + body.side * copysign(1.74, dot(b.pos - body.centre, body.side));
                b.spin = body.front * 6.;
            }
            b.asleep = false;
            changed = true;
            b.velocity.y -= 9.81 * dt;
            V previous = b.pos;
            b.pos += dt * b.velocity;
            if (!rigid)
                strike = max(strike, masonry(*this, b.pos, b.velocity, radius, b.fruit ? .36 : .16));
            double spin = length(b.spin);
            if (spin > 1.e-6)
                b.rotation = normalize(glm::angleAxis(dt * spin, b.spin / spin) * b.rotation);
            auto floor = sample(shop, road, b.pos);
            if (cargoParts || stone || segmented) {
                double h;
                if (onQuay(b.pos))
                    floor = {debrisFloor(b.pos), up};
                else if (int deck = deckAt(b.pos.x, b.pos.z, b.pos.y, h); deck >= 0)
                    floor = {h, normalize(V(0, 1, -road.world.objects[deck].lean))};
            }
            V normal = floor.normal;
            V axes = glm::abs(inverse(b.rotation) * normal);
            double extent = b.fruit ? radius : .5 * dot(axes, b.size);
            double over = extent - (b.pos.y - floor.y) * normal.y;
            if ((stone || part.metal() || cargoParts || part.kind == Part::Board || b.fruit) &&
                (b.wet > 0. || road.water(b.pos.x, b.pos.z).depth > 0.)) {
                double vertical = .5 * dot(glm::abs(glm::conjugate(b.rotation) * up), b.size);
                double density = stone ? 2.45 : part.metal() ? 4.8 : b.fruit ? .86 : .51;
                floatCargo(b, dt, floor.y, b.fruit ? radius : vertical, density, true);
            }
            if (part.kind == Part::Bar) {
                // Match every kink of the bent rail and both end collars
                // against the local grade, including a change at the kerb.
                over = -1.e6;
                for (const auto& section : shop.bentBars[b.owner]) {
                    V tip = b.pos + b.rotation * section.centre;
                    auto ground = sample(shop, road, tip);
                    V local = glm::abs(glm::conjugate(b.rotation) * ground.normal);
                    double support = section.radius * (local.y + local.z + (section.radius > .03 ? local.x : 0.));
                    double penetration = support - (tip.y - ground.y) * ground.normal.y;
                    if (penetration > over) {
                        over = penetration;
                        normal = ground.normal;
                    }
                }
            } else if (longBoard) {
                // One end can meet a rise before the middle reaches it.
                for (V end : {span, -span}) {
                    V tip = b.pos + end;
                    auto ground = sample(shop, road, tip);
                    double penetration = (ground.y + .038 - tip.y) * ground.normal.y;
                    if (penetration > over) {
                        over = penetration;
                        normal = ground.normal;
                    }
                }
            }
            double vn = dot(normal, b.velocity);
            if (dish && (part.size.y > .4 || tread || strike > 4. || (over >= 0. && vn < -2.65))) {
                // Split each original lathe into five pairs of sectors.
                // Keep its glaze, colour and rim instead of wood particles.
                for (int i = 0; i < 5; ++i) {
                    double angle = i * (2. * pi / 5.) + .84 * b.owner;
                    V dir(cos(angle), 0, sin(angle));
                    shop.shards.push_back({b.owner, i, b.pos,
                                           b.velocity * .24 + dir * (.74 + .18 * i) + up * (.62 + .17 * i), 0.,
                                           6. + 2. * i});
                }
                b.crushed = b.asleep = true;
                continue;
            }
            if (over >= 0.) {
                if ((stone || part.metal()) && vn < -1.45 && b.wet == 0. && soundDelay <= 0.) {
                    source = b.pos;
                    auto& channel = stone ? stoneHit : knock;
                    channel = max(channel, clip(-vn * .082, .08, .41));
                    soundDelay = .07;
                }
                b.pos.y += over / normal.y;
                V slide = b.velocity - normal * vn;
                double loss = (b.fruit ? .17 : .66) * (dt*9.81*(1.-b.lift) + .34*max(0.,-vn));
                slide *= max(0., 1. - loss / max(.0001, length(slide)));
                b.velocity = slide + normal * (vn < -.74 ? -vn * (b.fruit ? .37 : .19) : max(0., vn));
                if (b.fruit)
                    b.spin = cross(normal, slide) / radius;
                else {
                    V thin = b.size.x <= min(b.size.y, b.size.z) ? V(1, 0, 0)
                             : b.size.y <= b.size.z              ? up
                                                                 : V(0, 0, 1);
                    V face = b.rotation * thin;
                    if (dot(face, normal) < 0.)
                        face = -face;
                    if (part.kind == Part::Bar) {
                        // Rest on the plane of the bend. A straight bar
                        // has no preferred roll about its long axis.
                        const auto& line = shop.bentBars[b.owner];
                        V chord = line.back().centre - line.front().centre;
                        V bow = line[4].centre - line.front().centre;
                        V n = cross(chord, bow);
                        if (dot(n, n) > .0001) {
                            face = b.rotation * normalize(n);
                            if (dot(face, normal) < 0.)
                                face = -face;
                        }
                    }
                    b.spin = b.spin * exp(-dt * 11.) + cross(face, normal) * (dt * 123.);
                }
            }
            if (length(b.velocity) < .12 && length(b.spin) < .31 && over >= -.004)
                b.rest += dt;
            else
                b.rest = 0.;
            if (b.rest > .36 || (shop.age > 9. && !close && !b.afloat && over >= 0.) ||
                (b.afloat && b.wet > 12. && length(b.pos - body.centre) > 80.)) {
                b.asleep = true;
                b.velocity = b.spin = V(0.);
            }
            if (rigid && !b.asleep)
                b.travel = b.pos - previous;
            moving |= !b.asleep;
            include(b.pos);
        }
        if (moving && !rigid)
            separate(shop.parts);
        for (auto& shard : shop.shards) {
            if (shard.rate == 0.)
                continue;
            shard.velocity.y -= dt * 9.81;
            shard.pos += shard.velocity * dt;
            masonry(*this, shard.pos, shard.velocity, .024, .22);
            shard.turn += dt * shard.rate;
            double level = sample(shop, road, shard.pos).y + .009;
            if (shard.pos.y < level) {
                shard.pos.y = level;
                shard.velocity.y = abs(shard.velocity.y) * .22;
                shard.velocity *= exp(-dt * 14.);
                shard.rate *= exp(-dt * 16.);
                if (length(shard.velocity) < .14)
                    shard.rate = 0.;
            }
            changed = moving = true;
        }
        if (!shop.canopy.empty() && (shop.quiet <= .42 || close)) {
            fabric(shop, *this, body, dt);
            for (const auto& n : shop.canopy) {
                double drift = length(n.p - n.prev);
                changed |= drift > .00015;
                moving |= drift > .0012 && (shop.age < 6. || close);
                include(n.p);
            }
        }
        if (segmented && !moving && shop.quiet < .42 && shop.quiet + dt >= .42)
            changed = true; // Publish the last pose to the district shadow map.
        if (changed) {
            ++shop.revision;
            ++damageRevision;
        }
        shop.quiet = moving ? 0. : shop.quiet + dt;
    }
}
void Farm::marketVertices(int id, vector<glm::vec3>& vertices) const {
    const auto& shop = shops.at(id);
    const auto& item = road.world.objects[id];
    const auto& parts = road.world.wares.at(id);
    Q local = glm::conjugate(item.partBasis());
    for (const auto& p : parts)
        if (p.kind == Part::Cloth)
            for (int i = 0; i < p.count; ++i)
                vertices[p.first + i] = glm::vec3(shop.canopy[nodeIndex(i)].p);
    for (const auto& b : shop.parts) {
        const auto& p = parts[b.owner];
        if (b.crushed && !b.fruit)
            continue;
        Q rotation = b.rotation * local;
        V size = b.crushed ? V(1.59, .15, 1.33) : V(1.);
        for (int i = p.first; i < p.first + p.count; ++i) {
            V delta = vertex(item, i) - p.centre;
            vertices[i] = glm::vec3(b.pos + rotation * (delta * size));
        }
    }
    for (const auto& shard : shop.shards) {
        const auto& p = parts[shard.owner];
        double yaw = shard.sector * (2. * pi / 5.) + .84 * shard.owner;
        Q spin = glm::angleAxis(yaw, up) * glm::angleAxis(shard.rate == 0. ? pi * .5 : shard.turn, V(1, 0, 0));
        for (int band = 0; band < p.count; band += 40)
            for (int j = 0; j < 8; ++j) {
                int i = p.first + band + shard.sector * 8 + j;
                V d = vertex(item, i) - p.centre;
                d = spin * (d * .56);
                if (shard.rate == 0.)
                    d.y *= .15;
                vertices[i] = glm::vec3(shard.pos + d);
            }
    }
}
void Farm::breach(int id) {
    const auto& wall = road.world.objects[id];
    int pool = road.world.pools.at(wall.building);
    const auto& rim = road.world.objects[pool];
    auto& state = impacts[pool];
    if (state.lift <= 0.)
        state.lift = state.pressure = clip(rim.centre.y - wall.centre.y + .39, .4, .75);
    if (state.pressure <= 0.)
        return;
    V dir(wall.sine, 0, wall.cosine);
    V start = wall.centre + dir * wall.half.z;
    auto ground = [&](double x, double z) { return road.ground(start.x + x, start.z + z); };
    start.y = ground(0., 0.) + .029;
    V slope(ground(.5, 0.) - ground(-.5, 0.), 0., ground(0., .5) - ground(0., -.5));
    dir = normalize(dir - glm::clamp(slope * 2., V(-.45), V(.45)));
    spills.push_back({pool, start, dir, slope, 0., state.pressure, 1.});
    splashPoint = start;
    splashSound = 1.;
    ++damageRevision;
}
void Farm::drain(double dt) {
    // Flow through each opening scales with sqrt(head). A second breach
    // drains the same reservoir, never a fresh copy of it.
    for (auto& outlet : spills) {
        auto& pool = impacts.at(outlet.pool);
        if (pool.pressure > 0.) {
            double r = road.world.objects[outlet.pool].half.x;
            double drop = dt * 1.18 * sqrt(pool.pressure) / (r * r);
            pool.pressure = max(0., pool.pressure - drop);
            if (pool.pressure < .006)
                pool.pressure = 0.;
            pool.age += dt;
            ++damageRevision;
        }
        outlet.age += dt;
        outlet.head = pool.pressure;
        if (outlet.head == 0.)
            outlet.life = max(0., outlet.life - dt * .0625);
    }
    erase_if(spills, [](const Spill& s) { return s.life <= 0.; });
}
void Farm::wetPaving(const Car& car, Road::Footprint& tyres) const {
    V f(cos(car.h), 0, sin(car.h)), s(-f.z, 0, f.x);
    for (const auto& e : spills) {
        V d = V(car.x, car.ride.y, car.z) - e.centre();
        if (abs(d.x) > 5. || abs(d.z) > 5. || (car.ride.active && abs(d.y) > 2.))
            continue;
        for (int i = 0; i < 4; i++) {
            V delta = d + f * car.axle(i) + s * car.trackOffset(i);
            double w = e.life * smooth(1., .62, hypot(delta.x, delta.z) / e.radius());
            if (w <= 0.)
                continue;
            tyres.wet[i] = max(tyres.wet[i], w);
            tyres.dirt -= tyres.soil[i] * .25;
            tyres.turf -= tyres.grass[i] * .25;
            tyres.soil[i] = tyres.grass[i] = 0.;
        }
    }
}
} // namespace coast
