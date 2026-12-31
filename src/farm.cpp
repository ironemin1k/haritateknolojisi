#include "game.h"

namespace coast {
namespace {
const V up(0, 1, 0);
V rightOf(V a) {
    return {-a.z, 0, a.x};
}
V flat(V a) {
    return {a.x, 0, a.z};
}
double sq(double x) {
    return x * x;
}
double planeDistance(V p) {
    return sq(p.x) + sq(p.z);
}
struct Contact {
    V normal{0};
    double depth = 1e6;
};
// Separating axes in the ground plane. Normal points out of the obstacle.
Contact contact(V delta, V forward, V axis, double length, double width, const Car& car) {
    V side = rightOf(forward), across = rightOf(axis);
    Contact out;
    for (V n : {axis, across, forward, side}) {
        double radius = .5 * (car.nose() + car.tail()) * abs(dot(n, forward)) + car.width() * abs(dot(n, side)) +
                        length * abs(dot(n, axis)) + width * abs(dot(n, across));
        double distance = dot(delta, n), over = radius - abs(distance);
        if (over <= 0)
            return {{0, 0, 0}, 0};
        if (over < out.depth)
            out = {distance < 0 ? -n : n, over};
    }
    return out;
}
// Intersect a hull section with the actual car footprint. The lowest
// point of a pitching car can be a corner or the middle of a rail.
struct HullPatch {
    array<V, 12> p;
    int count = 4;
    HullPatch(V centre, V axis, V across, double half, double beam, V front, V side, const Car& car) {
        V u = axis * half, v = across * beam;
        p[0] = centre - u - v;
        p[1] = centre + u - v;
        p[2] = centre + u + v;
        p[3] = centre - u + v;
        cut(front, car.nose());
        cut(-front, car.tail());
        cut(side, car.width());
        cut(-side, car.width());
    }
    void cut(V normal, double limit) {
        if (count == 0)
            return;
        array<V, 12> next;
        int end = 0;
        V a = p[count - 1];
        double sa = dot(a, normal) - limit;
        for (int j = 0; j < count; ++j) {
            V b = p[j];
            double sb = dot(b, normal) - limit;
            if ((sa < 0.) != (sb < 0.))
                next[end++] = a + (b - a) * (sa / (sa - sb));
            if (sb < 0.)
                next[end++] = b;
            a = b;
            sa = sb;
        }
        count = end;
        copy_n(next.begin(), count, p.begin());
    }
};
} // namespace

// Waterline contacts use the lengths and beams from the hull builder. A
// mooring yields under load, while a breach vents the hull and stops its wake.
double Farm::harbour(Car& car, double dt, Bodywork& body) {
    V front(cos(car.h), 0, sin(car.h)), side = rightOf(front);
    V middle = V(car.x, 0, car.z) + front * car.centre();
    double peak = 0;
    for (size_t i = 0; i < hulls.size(); ++i) {
        auto& hull = hulls[i];
        const auto& b = road.world.boats[i];
        // A floating load can tension a mooring without damaging the hull.
        if (hull.damage > 0. ||
            dot(hull.velocity, hull.velocity) + dot(hull.offset, hull.offset) + sq(hull.rate) + sq(hull.roll) >
                1.e-13) {
            if (hull.breached()) {
                hull.flood = min(1., hull.flood + dt * (b.span < 3. ? .61 : .34));
            }
            double target = hull.list * smooth(.0, .85, hull.flood);
            hull.rate += dt * (23. * (target - hull.roll) - 3.8 * hull.rate);
            hull.roll += dt * hull.rate;
            double flotation = -hull.draft * smooth(.0, 1., hull.flood);
            hull.velocity.y += dt * (42. * (flotation - hull.offset.y) - 7.1 * hull.velocity.y);
            V v = flat(hull.velocity);
            hull.velocity -= dt * (v * (1.05 + .51 * length(v)) + flat(hull.offset) * (hull.breached() ? 0. : 2.7));
            hull.offset += dt * hull.velocity;
        }
        if (!car.ride.active || car.ride.y > 3.8 || car.ride.y + 2.6 < -.5 + hull.offset.y)
            continue;
        V centre = b.centre(hull.breached() ? hull.stoppedAt : seaTime) + hull.offset;
        V delta = flat(middle - centre);
        if (planeDistance(delta) > sq(b.span + 3.6))
            continue;
        double heading = b.yaw(seaTime);
        V axis(cos(heading), 0, -sin(heading)), across = rightOf(axis);
        double level = centre.y + b.bob(seaTime) * (1. - hull.flood);
        double reach = 0., lateral = 0., floor = 0., vertical = -1.;
        V boatFromCar = front * car.centre() - delta;
        // Three stations taper towards the bow. Resolve only the deepest
        // overlap so straddling stations cannot double the impact energy.
        Contact best{{0, 0, 0}, 0};
        for (auto section : {V(-.31, .69, .96), V(.56, .18, .79), V(.87, .13, .49)}) {
            auto h = contact(delta - axis * (section.x * b.span), front, axis, section.y * b.span,
                             section.z * b.beam, car);
            if (h.depth <= 0.)
                continue;
            HullPatch patch(boatFromCar + axis * (section.x * b.span), axis, across, section.y * b.span,
                            section.z * b.beam, front, side, car);
            // The rail curves up at the ends. Evaluate the clipped
            // corners and edge centres so a level landing stays symmetric.
            for (int j = 0; j < patch.count; ++j) {
                V a = patch.p[j], end = patch.p[(j + 1) % patch.count];
                for (V arm : {(a + end) * .5, a}) {
                    double x = dot(arm, front), z = dot(arm, side);
                    double y = car.ride.y + x * car.ride.pitch + z * car.ride.bank;
                    double along = clip(dot(arm - boatFromCar, axis) / b.span, -1., 1.);
                    double rail = level + .55 + .35 * sq(along) + .5 * pow(.5 * (along + 1.), 3.);
                    double d = rail - y - .06;
                    if (d < 0. || y + 1.27 < level - .39)
                        continue;
                    if (h.depth > best.depth)
                        best = h;
                    if (d <= vertical + .0001)
                        continue;
                    vertical = d;
                    floor = y;
                    reach = x;
                    lateral = z;
                }
            }
        }
        if (best.depth <= 0.)
            continue;
        // A jump off the quay can land on the gunwale from above. Resolve
        // the shallower contact instead of ejecting the car sideways.
        bool deck = vertical < best.depth && floor > level;
        V n = deck ? up : best.normal;
        V arm = deck ? front * reach + side * lateral
                     : front * clip(dot(front, -n) * 3. + car.centre(), -car.tail(), car.nose()) +
                           side * clip(dot(side, -n) * 2., -car.width(), car.width());
        double lever = arm.x * n.z - arm.z * n.x;
        double mass = b.span < 3. ? 320. : b.span * b.beam * 420.;
        V relative = front * car.v + side * car.vy + up * car.ride.vy - hull.velocity -
                     (hull.breached() ? V(0.) : axis * b.speed);
        double speed = -dot(relative, n) - car.r * lever;
        if (deck)
            speed -= car.ride.dp * reach + car.ride.db * lateral;
        double separation = min(.27, best.depth * .82) * mass / (mass + car.impactMass);
        car.x += n.x * separation;
        car.z += n.z * separation;
        if (speed <= .005)
            continue;
        // Added mass of displaced water resists the downward impulse.
        if (deck)
            mass *= 1.85;
        double pitchInertia = max(1., car.yawRadius2 * car.impactMass - 80.);
        double rollInertia = 275. + .18 * max(0., car.impactMass - 1068.);
        double rotation = deck ? sq(reach) / pitchInertia + sq(lateral) / rollInertia
                               : sq(lever) / (car.impactMass * car.yawRadius2);
        double reduced = 1. / (1. / car.impactMass + rotation + 1. / mass);
        double impulse = 1.09 * reduced * speed;
        double loss = impulse / car.impactMass;
        car.v += loss * dot(n, front);
        car.vy += loss * dot(n, side);
        car.ride.vy += loss * n.y;
        car.r = clip(car.r + loss * lever / car.yawRadius2, -3., 3.);
        hull.velocity -= n * (impulse / mass);
        double shear = 0.;
        if (deck) {
            car.ride.dp += impulse * reach / pitchInertia;
            car.ride.db += impulse * lateral / rollInertia;
            double slide = length(flat(relative));
            if (slide > .001) {
                double inverse = 1. / mass + 1. / car.impactMass;
                double friction = min(slide / inverse, .38 * impulse);
                V drag = flat(relative) * (friction / slide);
                car.v -= dot(drag, front) / car.impactMass;
                car.vy -= dot(drag, side) / car.impactMass;
                hull.velocity += drag / mass;
                shear = friction * (slide - .5 * inverse * friction);
            }
        }
        double dir = deck ? clip(dot(delta, across) / b.beam, -1., 1.) : dot(n, across);
        hull.rate += clip((dir + .16) * impulse / (mass * b.beam), -3., 3.);
        V contactPoint = V(car.x, level + .21, car.z) + arm;
        if (speed > 1.2) {
            if (car.sferza && !deck)
                body.strike(car, n, arm, loss, road);
            car.impactPoint = arm;
            car.shake = max(car.shake, clip(loss * .15));
            peak = max(peak, clip(loss * .11));
            splash(contactPoint, clip(speed * .076));
            source = contactPoint;
            knock = max(knock, clip(loss * .12));
        }
        hitHull(i, contactPoint, n, .5 * reduced * sq(speed) + shear, speed, deck, dir);
    }
    return peak;
}

void Farm::hitHull(size_t i, V contactPoint, V n, double energy, double speed, bool deck, double dir) {
    auto& hull = hulls[i];
    const auto& b = road.world.boats[i];
    if (hull.breached())
        return;
    hull.damage += energy / ((b.span < 3. ? 10800. : 11500. * b.span) * (deck ? .57 : 1.));
    if (!hull.breached())
        return;
    double heading = b.yaw(seaTime);
    V axis(cos(heading), 0, -sin(heading));
    V centre = b.centre(seaTime) + hull.offset;
    hull.stoppedAt = seaTime;
    hull.velocity += axis * b.speed;
    hull.list = (dir >= 0 ? 1. : -1.) * (b.span < 3. ? 1.65 : .84);
    hull.draft = clip(.19 - road.ground(centre.x, centre.z), .32, 2.9);
    snap = max(snap, clip(.32 + speed * .03));
    for (int j = 0; j < 12; ++j) {
        if (fragments.size() >= 420)
            fragments.pop_front();
        double a = 2.4 * j + double(i);
        V spin = normalize(V(cos(a), .36, sin(a)));
        V kick = spin * (1.7 + .32 * (j % 5)) + up * (1. + .38 * (j % 6)) - n * min(5., .27 * speed);
        fragments.push_back(
            {contactPoint + spin * .32, kick, spin, V(.22 + .09 * (j % 6), .063, .095), a, 5. * sin(a), 0., false});
    }
}

Farm::Farm(const Road& r) : road(r), hulls(r.world.boats.size()) {
    loadCargo();
    pieces.reserve(1200);
    sweep.reserve(1200);
}

bool Farm::occupied(double x, double z, double radius) const {
    for (const auto& item : items) {
        if (item.kind == Pennant)
            continue;
        auto& spec = materials[item.kind];
        if (!item.broken() && planeDistance(item.home - V(x, 0, z)) < sq(radius + hypot(spec.span, spec.width)))
            return true;
    }
    return false;
}

void Farm::shatter(int index, V drive, double speed, double strike) {
    auto& o = items[index];
    o.damage = 1;
    o.age = 0;
    auto random = [&]() {
        sequence = sequence * 1664525u + 1013904223u;
        return (sequence >> 8) * (1. / 16777216);
    };
    double kick = clip(speed * .52, 1.5, 14);
    auto emit = [&](V local, V size, Q turn, bool fruit = false) {
        V p = o.home + o.orientation * local;
        double proximity = 1. - clip(abs(local.x - strike) / 2.9);
        V v = drive * (kick * (.46 + .44 * random() + .25 * proximity)) +
              up * ((1 + random() * 2.9) * (.5 + kick * .061)) +
              o.axis * ((local.x - strike) * 1.6 + random() * 3 - 1.5);
        V spin = V(random() - .5, random() - .5, random() - .5) * (6. + kick * 1.1);
        pieces.push_back({p, v, spin, size, o.orientation * turn, index, fruit, false, o.s});
    };
    Q identity(1, 0, 0, 0);
    if (o.kind == Tree) {
        o.hinge = inverse(o.orientation) * normalize(cross(up, drive));
        o.base = o.home;
        o.drift = drive * min(13., speed * .67);
        for (int i = 0; i < 8; i++) {
            double a = i * 2.4;
            emit(o.scale * V(1.06 * cos(a), 1.63 + random() * .73, 1.06 * sin(a)), V(.87 + random() * .26),
                 identity, true);
        }
    } else if (o.kind == Crate) {
        for (int side : {-1, 1}) {
            for (double y : {.17, .45})
                emit({0, y, side * .34}, {.97, .17, .045}, identity);
            emit({side * .46, .25, 0}, {.68, .39, .06}, glm::angleAxis(pi / 2, up));
        }
        emit({0, .08, 0}, {.96, .065, .69}, identity);
        for (int i = 0; i < 20; i++)
            emit({(i % 5 - 2) * .159, .508, (i / 5 - 1.5) * .152}, V(.84 + random() * .23), identity, true);
        for (int i = 0; i < 8; i++)
            emit({(i % 4 - 1.5) * .16, .624, (i / 4 - .5) * .158}, V(.86 + random() * .18), identity, true);
    } else {
        for (int side : {-1, 1})
            emit({side * 1.52, .53, 0}, {1.16, .146, .146}, glm::angleAxis(pi / 2, V(0, 0, 1)));
        for (double y : {.405, .88}) {
            double cut = clip(strike + random() * .5 - .25, -.91, .91);
            for (int side : {-1, 1})
                emit({(cut + side * 1.59) * .5, y, .1}, {1.59 - side * cut, .133, .073}, identity);
        }
        for (int j = 0; j < 3; j++)
            emit({strike, .46 + random() * .47, 0}, {.18 + random() * .21, .029, .032}, identity);
    }
    if (snap == 0)
        source = o.home;
    snap = max(snap, clip(.42 + speed / 24));
}

Farm::Q Farm::Object::rotation() const {
    double angle = bend;
    if (broken() && kind == Tree) {
        angle = mix(bend, 1.18, smooth(0, .48, age));
        if (age > .48)
            angle += .09 * sin((age - .48) * 21) * exp(-7 * (age - .48));
    }
    return orientation * glm::angleAxis(angle, hinge);
}

void Farm::topple(Object& tree, const Car& c, double dt) {
    V front(cos(c.h), 0, sin(c.h)), side = rightOf(front), car(c.x, 0, c.z);
    double speed = length(tree.drift);
    if (speed == 0 && planeDistance(tree.base - car) > 49)
        return;
    V old = tree.base;
    tree.base += tree.drift * dt;
    tree.drift *= max(0., 1. - dt * (.78 + 5.4 / max(speed, .001)));
    // The severed root, fork and crown slide over the ground as a unit.
    // Keep the hard branches outside the bumper while the crown folds over.
    V trunk = flat(tree.rotation() * up) * tree.scale;
    for (double h : {.04, 1.05, 2.15}) {
        V delta = flat(tree.base) + trunk * h - car;
        double x = dot(delta, front), z = dot(delta, side);
        double radius = (h > 2 ? .96 : .145) * tree.scale;
        double dx = Driver::halfLength + radius - abs(x), dz = Driver::halfWidth + radius - abs(z);
        if (dx <= 0 || dz <= 0)
            continue;
        V axis = dx < dz ? front * copysign(1., x) : side * copysign(1., z);
        double hit = max(0., dot(front * c.v + side * c.vy - tree.drift, axis));
        tree.base += axis * (min(dx, dz) + .003);
        tree.drift += axis * hit;
        if (dx < dz)
            tree.drift += side * copysign(hit * .23, z);
    }
    if (tree.base != old) {
        auto spot = road.nearest(tree.base.x, tree.base.z);
        auto roadPoint = road.at(spot.s);
        tree.base.y = roadPoint.y + road.surface(spot.s, spot.u, roadPoint.bank) + .10 * smooth(0, .45, tree.age);
    }
}

void Farm::step(Car& c, double dt, const vector<Vehicle>& traffic, Bodywork* work) {
    dt *= share;
    V car(c.x, 0, c.z), front(cos(c.h), 0, sin(c.h)), side = rightOf(front);
    soundDelay = max(0., soundDelay - dt);
    for (int i = 0; i < int(items.size()); i++) {
        auto& o = items[i];
        V delta = car - flat(o.home);
        double d2 = dot(delta, delta);
        if (o.kind == Pennant) {
            const bool pushed = d2 < 8 && abs(dot(delta, side)) < c.width() + .08 &&
                                abs(dot(delta, front) + c.centre()) < .5 * (c.nose() + c.tail()) + .08 &&
                                (!c.ride.active || c.ride.y < o.home.y + 2.6 * o.scale);
            if (pushed && !o.touching) {
                V motion = front * c.v + side * c.vy;
                if (length(motion) < .1)
                    motion = front;
                o.hinge = inverse(o.orientation) * normalize(cross(up, motion));
                o.rate = clip(length(motion) * .7, 0., 15.);
            }
            o.touching = pushed;
            if (pushed || abs(o.rate) + abs(o.bend) > .00001) {
                o.rate += ((pushed ? 1.43 - o.bend : -o.bend) * 134. - o.rate * 10.) * dt;
                o.bend = clip(o.bend + dt * o.rate, -.42, 1.51);
            }
            continue;
        }
        if (o.broken()) {
            o.age += dt;
            if (o.kind == Tree)
                topple(o, c, dt);
            if (o.age < 24 || d2 < sq(235.))
                continue;
            bool clear = true;
            for (const auto& v : traffic) {
                if (!v.visible || abs(v.s - o.s) > 18)
                    continue;
                auto a = road.at(v.s);
                if (planeDistance(V(a.x - a.hz * v.u, 0, a.z + a.hx * v.u) - o.home) < 100)
                    clear = false;
            }
            for (const auto& p : pieces)
                if (p.owner != i && !p.asleep && planeDistance(p.pos - o.home) < 25)
                    clear = false;
            if (clear) {
                erase_if(pieces, [i](const Piece& p) { return p.owner == i; });
                o.damage = o.bend = o.rate = o.tilt = o.age = o.strain = 0;
                o.touching = false;
            }
            continue;
        }
        if (abs(o.rate) + abs(o.bend - o.tilt) > 1e-6) {
            o.rate += ((o.tilt - o.bend) * 128 - o.rate * 10) * dt;
            o.bend = clip(o.bend + o.rate * dt, -.54, .54);
        }
        if (d2 > 25 || (c.ride.active && c.ride.y > o.home.y + (o.kind == Tree   ? 3.3
                                                                : o.kind == Rail ? 1.2
                                                                                 : .8))) {
            o.touching = false;
            o.strain = 0;
            continue;
        }
        const auto& spec = materials[o.kind];
        double span = spec.span;
        Contact hit = contact(delta + front * c.centre(), front, o.axis, span, spec.width, c);
        if (!hit.depth) {
            o.touching = false;
            o.strain = max(0., o.strain - 2 * dt);
            continue;
        }
        V velocity = front * c.v + side * c.vy;
        double strike = clip(dot(delta, o.axis), -span, span);
        V arm = o.axis * strike - delta;
        double incoming = max(0., -dot(velocity + c.r * rightOf(arm), hit.normal));
        double mass = c.impactMass, overload = spec.fractureEnergy * sq(o.scale);
        // Only the velocity normal to the surface contributes to crushing.
        // A sustained push loads the fasteners but repeated solver ticks
        // during one touch never count as separate impacts.
        if (!o.touching && incoming > .09) {
            double energy = .5 * mass * sq(incoming);
            double direction = dot(-hit.normal, rightOf(o.axis)) < 0 ? -1 : 1;
            if (o.kind != Rail) {
                V push = glm::inverse(o.orientation) * (-hit.normal);
                o.hinge = normalize(cross(up, push));
                direction = 1;
            }
            o.damage += energy / overload;
            o.rate += direction * min(4.1, incoming * .93);
            o.tilt = direction * min(.38, .36 * o.damage);
            if (incoming > .5 && soundDelay == 0) {
                knock = max(knock, clip(.13 + incoming * .054, 0., .53));
                source = o.home;
                soundDelay = .12;
            }
        }
        bool firstContact = !o.touching;
        o.touching = true;
        if (c.throttle > .25) {
            o.strain += dt * c.throttle;
            if (o.strain > .13)
                o.damage += dt * c.throttle * spec.yieldRate;
        }
        bool broken = o.damage >= 1.;
        double impulse =
            broken ? min(incoming, spec.drag * incoming + min(1.65, overload / (mass * max(1., incoming))))
                   : incoming * 1.055;
        if (work && firstContact && c.protection <= 0)
            work->strike(c, hit.normal, arm, min(incoming, sqrt(2 * incoming * impulse)), road);
        c.v += dot(hit.normal, front) * impulse;
        c.vy += dot(hit.normal, side) * impulse;
        c.r = clip(c.r + clip(dot(rightOf(arm), hit.normal) * impulse * .084, -.52, .52), -3., 3.);
        c.shake = max(c.shake, clip(incoming * .053, 0., .65));
        if (broken) {
            V drive = length(velocity) > .3 ? normalize(velocity) : -hit.normal;
            shatter(i, drive, incoming, strike);
        } else {
            c.x += hit.normal.x * hit.depth * .8;
            c.z += hit.normal.z * hit.depth * .8;
        }
    }
    if (!pieces.empty())
        scatter(c, dt);
}

namespace {
// The manifold normal points from B toward A. Project the boards onto their
// six face normals and nine edge cross products. Fruit uses sphere contacts.
Contact debrisContact(const Farm::Piece& a, const Farm::Piece& b) {
    V delta = a.pos - b.pos;
    if (a.fruit && b.fruit) {
        double d = length(delta);
        return {d > 1e-8 ? delta / d : V(1, 0, 0), .076 * (a.size.x + b.size.x) - d};
    }
    if (a.fruit || b.fruit) {
        auto& board = a.fruit ? b : a;
        auto& fruit = a.fruit ? a : b;
        V local = inverse(board.rotation) * (fruit.pos - board.pos), half = board.size * .5;
        V toFruit = local - glm::clamp(local, -half, half);
        double d = length(toFruit);
        V n;
        if (d > 1e-8)
            n = toFruit / d;
        else {
            V gap = half - glm::abs(local);
            int axis = gap.x < gap.y ? 0 : 1;
            if (gap.z < gap[axis])
                axis = 2;
            n = V(0);
            n[axis] = copysign(1., local[axis]);
            d = -gap[axis];
        }
        return {board.rotation * (a.fruit ? n : -n), .076 * fruit.size.x - d};
    }
    auto A = glm::mat3_cast(a.rotation), B = glm::mat3_cast(b.rotation);
    Contact out;
    auto test = [&](V n) {
        double mag = dot(n, n);
        if (mag < 1e-9)
            return true;
        n /= sqrt(mag);
        double reach = .5 * (dot(glm::abs(n * A), a.size) + dot(glm::abs(n * B), b.size));
        double side = dot(n, delta), depth = reach - abs(side);
        if (depth <= 0)
            return false;
        if (depth < out.depth)
            out = {side < 0 ? -n : n, depth};
        return true;
    };
    for (int i = 0; i < 3; i++) {
        if (!test(A[i]) || !test(B[i]))
            return {V(0), 0};
        for (int j = 0; j < 3; j++)
            if (!test(cross(A[i], B[j])))
                return {V(0), 0};
    }
    return out;
}
} // namespace

double Farm::pieceContact(const Piece& a, const Piece& b, V& normal) {
    auto c = debrisContact(a, b);
    normal = c.normal;
    return c.depth;
}
void Farm::separate(vector<Piece>& group) {
    if (none_of(group.begin(), group.end(), [](const Piece& b) { return !b.asleep; }))
        return;
    sweep.clear();
    for (size_t i = 0; i < group.size(); i++) {
        auto& b = group[i];
        if (b.crushed)
            continue;
        V ext(.076 * b.size.x);
        if (!b.fruit) {
            auto axes = glm::mat3_cast(b.rotation);
            ext = (glm::abs(axes[0]) * b.size.x + glm::abs(axes[1]) * b.size.y + glm::abs(axes[2]) * b.size.z) * .5;
        }
        sweep.push_back({i, b.pos - ext, b.pos + ext});
    }
    sort(sweep.begin(), sweep.end(), [](auto& a, auto& b) { return a.lo.x < b.lo.x; });
    auto mass = [](const Piece& b) { return b.fruit ? .24 : max(.085, 510 * b.size.x * b.size.y * b.size.z); };
    for (size_t i = 0; i < sweep.size(); i++) {
        auto& l = sweep[i];
        auto& a = group[l.id];
        for (size_t j = i + 1; j < sweep.size() && sweep[j].lo.x < l.hi.x; j++) {
            auto& r = sweep[j];
            auto& b = group[r.id];
            if ((a.asleep && b.asleep) || l.hi.y < r.lo.y || l.lo.y > r.hi.y || l.hi.z < r.lo.z || l.lo.z > r.hi.z)
                continue;
            auto hit = debrisContact(a, b);
            if (hit.depth <= 0)
                continue;
            double speed = max(0., dot(b.velocity - a.velocity, hit.normal));
            if (speed > .65) {
                a.asleep = b.asleep = false;
                a.rest = b.rest = 0;
            }
            double wa = a.asleep ? 0. : 1. / mass(a), wb = b.asleep ? 0. : 1. / mass(b);
            V n = hit.normal / (wa + wb);
            V shift = n * min(.09, max(0., hit.depth - .001) * .76);
            a.pos += shift * wa;
            b.pos -= shift * wb;
            V impulse = n * (speed * (speed < .55 ? 1. : (a.fruit || b.fruit ? 1.32 : 1.18)));
            a.velocity += impulse * wa;
            b.velocity -= impulse * wb;
        }
    }
}

void Farm::scatter(Car& c, double dt) {
    V car(c.x, 0, c.z), front(cos(c.h), 0, sin(c.h)), side = rightOf(front);
    V vehicle = front * c.v + side * c.vy;
    auto roadPos = road.at(c.s);
    double level = c.ride.active ? c.ride.y : roadPos.y + road.surface(c.s, c.u, roadPos.bank);
    for (auto& b : pieces) {
        if (b.crushed)
            continue;
        V delta = flat(b.pos) - car;
        bool underTyre = false;
        if (planeDistance(delta) < 16) {
            double x = dot(delta, front), z = dot(delta, side);
            // Use the visible hub positions. A low object can pass between the
            // wheels and only gets squashed when it reaches a contact patch.
            bool nearFront = x > 0;
            int wheel = (nearFront ? 0 : 2) + (z > 0);
            double along = x - c.axle(wheel);
            double across = z - c.trackOffset(wheel);
            double steer = nearFront ? c.steer : 0.;
            underTyre = b.fruit && c.ride.load[wheel] > .02 &&
                        abs(along * cos(steer) + across * sin(steer)) < .29 &&
                        abs(across * cos(steer) - along * sin(steer)) < .203 && b.pos.y < level + .33;
            auto extent = [&](V n) {
                return b.fruit ? .076 * b.size.x : dot(glm::abs(glm::inverse(b.rotation) * n), b.size) * .5;
            };
            double vertical = extent(up);
            double dx = (x > 0 ? c.nose() : c.tail()) + extent(front) - abs(x),
                   dz = c.width() + extent(side) - abs(z);
            if (!underTyre && dx > 0 && dz > 0 && b.pos.y + vertical > level + .18 &&
                b.pos.y - vertical < level + 1.38) {
                V push = (dx < dz ? front * (x < 0 ? -1. : 1.) : side * (z < 0 ? -1. : 1.));
                double speed = max(0., dot(vehicle + c.r * rightOf(delta) - b.velocity, push));
                b.pos += push * (min(dx, dz) + .002);
                b.velocity += push * (speed * 1.06 + .12);
                b.spin += cross(up, push) * min(7., speed * 1.35);
                b.asleep = false;
                b.rest = 0;
                if (!b.fruit)
                    c.v -= sign(c.v) * min(abs(c.v), min(.046, speed * (b.size.x * b.size.y * b.size.z) * .11));
            }
        }
        if (b.asleep && !underTyre)
            continue;
        b.velocity.y -= 9.81 * dt;
        b.pos += b.velocity * dt;
        double omega = length(b.spin);
        if (omega > .00001)
            b.rotation = normalize(glm::angleAxis(dt * omega, b.spin / omega) * b.rotation);
        auto a = road.at(b.station);
        b.station += (b.pos.x - a.x) * a.hx + (b.pos.z - a.z) * a.hz;
        a = road.at(b.station);
        double u = (b.pos.z - a.z) * a.hx - (b.pos.x - a.x) * a.hz;
        auto surface = [&](double s, double offset) {
            auto p = road.at(s);
            return p.y + road.surface(s, offset, p.bank);
        };
        double floor = surface(b.station, u);
        double rise = (surface(b.station + .45, u) - surface(b.station - .45, u)) / .9;
        double bank = (surface(b.station, u + .45) - surface(b.station, u - .45)) / .9;
        V normal = normalize(V(-rise * a.hx + bank * a.hz, 1, -rise * a.hz - bank * a.hx));
        V axes = glm::inverse(b.rotation) * normal;
        double extent = b.fruit ? .076 * b.size.x : dot(glm::abs(axes), b.size) * .5;
        double penetration = extent - (b.pos.y - floor) * normal.y;
        if (penetration <= 0)
            continue;
        b.pos.y += penetration / normal.y;
        if (underTyre) {
            b.crushed = b.asleep = true;
            b.rotation = Q(up, normal);
            b.pos.y = floor + .012;
            b.size *= V(1.47, .17, 1.31);
            b.velocity = b.spin = V(0);
            continue;
        }
        double vn = dot(normal, b.velocity);
        V horizontal = b.velocity - normal * vn;
        if (!b.fruit && vn < -2.4 && soundDelay <= 0 && planeDistance(delta) < 650) {
            knock = clip(-vn * .042, .1, .36);
            source = b.pos;
            soundDelay = .135;
        }
        double friction = b.fruit ? .12 : .66;
        double decel = friction * (dt * 9.81 + max(0., -vn) * .41);
        horizontal *= max(0., 1. - decel / max(.0001, length(horizontal)));
        b.velocity = horizontal + normal * (vn < -.85 ? -vn * (b.fruit ? .42 : .22) : max(0., vn));
        if (b.fruit)
            b.spin = cross(normal, horizontal) / extent;
        else {
            // Settle the flat face on the actual slope, not on a horizontal plane.
            V localUp = b.size.y < b.size.z ? V(0, 1, 0) : V(0, 0, 1);
            V face = b.rotation * localUp;
            if (dot(face, normal) < 0)
                face = -face;
            b.spin = b.spin * exp(-10. * dt) + cross(face, normal) * (dt * 100.);
        }
        double speed = length(b.velocity);
        if (speed < .16 && length(b.spin) < .38)
            b.rest += dt;
        else
            b.rest = 0;
        if (b.rest > .38 || items[b.owner].age > 13.) {
            b.velocity = b.spin = V(0);
            b.asleep = true;
        }
    }
    separate();
}

Farm::Counts Farm::draw(unordered_map<string, vector<glm::vec4>>& streams, bool live, V eye, V focus) const {
    struct Batch {
        vector<glm::vec4>&pos, &q, &size;
        uint32_t& count;
        void put(const V& p, const Q& angle, V dims = V(1.), double coverage = 1.) {
            if (count >= pos.size())
                throw runtime_error("Farm instance pool overflow");
            pos[count] = glm::vec4(p, 1);
            q[count] = glm::vec4(angle.x, angle.y, angle.z, angle.w);
            size[count++] = glm::vec4(dims, coverage);
        }
    };
    Counts counts{};
    auto batch = [&](Kind kind) {
        string key = string("farm.") + names[kind] + ".farm_";
        return Batch{streams.at(key + "pos"), streams.at(key + "q"), streams.at(key + "size"), counts[kind]};
    };
    Batch batches[] = {batch(Rail),  batch(Crate),  batch(Tree), batch(Pennant),
                       batch(Board), batch(Orange), batch(Stone), batch(Brick)};
    V toCar = focus - eye;
    double range2 = dot(toCar, toCar);
    for (auto& o : items) {
        if (planeDistance(eye - o.home) > sq(800.) || (live && o.broken() && o.kind != Tree))
            continue;
        V base = live && o.broken() ? o.base : o.home;
        V dims(o.scale);
        Q rotation = live ? o.rotation() : o.orientation;
        double coverage = 1.;
        // Fade only a crown obstructing the chase camera. Use the moving
        // centre of the foliage so the effect follows a falling trunk.
        if (o.kind == Tree && live && range2 > 9 && planeDistance(base - focus) < 225) {
            V crown = base + rotation * (up * (2.14 * o.scale)) - eye;
            double along = dot(crown, toCar) / range2;
            double d = length(crown - toCar * clip(along)) / o.scale;
            coverage = mix(.07, 1., smooth(.95, 2.12, d));
        }
        batches[o.kind].put(base, rotation, dims, coverage);
    }
    if (live)
        for (auto& b : pieces)
            if (planeDistance(eye - b.pos) < sq(250.))
                batches[b.fruit ? Orange : Board].put(b.pos, b.rotation, b.size);
    if (live) {
        for (const auto& piece : fragments) {
            // What a wall loses is the wall's own dressed limestone, not a grey pebble. In front of the lens it makes room.
            const bool dressed = piece.clay >= 0. || piece.stone && !piece.floating;
            auto& b = batches[dressed ? Brick : piece.stone ? Stone : Board];
            const double clear = clip((length(eye - piece.pos) - .8) / 1.5);
            if (clear > .01 && b.count < b.pos.size() && planeDistance(eye - piece.pos) < sq(210.))
                b.put(piece.pos, piece.rotation, piece.size * clear * (piece.keep ? 1. : clip(14. - piece.age)),
                      piece.clay >= 0. ? piece.clay : dressed ? .5 + .24 * sin(41. * (piece.size.x + piece.size.z)) : piece.floating ? 0. : 1.);
        }
        // The same bodies supply the render and tyre positions after
        // settling. No decorative rubble is regenerated at the impact.
        auto drawBlock = [&](const Brickwork& block) {
            auto& b = batches[Brick];
            if (b.count < b.pos.size() && planeDistance(eye - block.pos) < sq(105.))
                b.put(block.pos, block.rotation, block.size, block.clay >= 0. ? block.clay : .5 + .24 * sin(41. * (block.size.x + block.size.z)));
        };
        for (const auto& [id, edge] : returns)
            if (planeDistance(eye - road.world.objects[id].centre) < sq(112.))
                for (auto& block : edge)
                    drawBlock(block);
        for (const auto& [cell, stones] : rubble) {
            if (stones.empty() || planeDistance(eye - stones.front().pos) > sq(122.))
                continue;
            for (auto& block : stones)
                drawBlock(block);
        }
    }
    return counts;
}
} // namespace coast
