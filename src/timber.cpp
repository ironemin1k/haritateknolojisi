#include "game.h"

namespace coast {
namespace {
const V vertical(0., 1., 0.);
using Solid = Road::Landscape::Object;

struct Trunk {
    using Q = glm::dquat;
    V root, stem, bend;
    double thick, thin;
    bool post, arm;
    Trunk(const Solid& o, const Farm::Blow& b, double angle) {
        Q rotation = glm::angleAxis(angle, b.axis);
        post = o.kind == "lamp";
        V foot = o.centre - vertical * o.half.y;
        if (post)
            foot.y = max(foot.y, b.base.y - .075);
        const bool cut=o.kind=="tree" && o.buffer==WildSurvey::buffer;
        const double left=cut ? b.strike.y-foot.y : 0.;
        root = cut ? b.base : b.base + rotation * (foot - b.base);
        stem = rotation * (vertical * (2. * o.half.y-left));
        bend = rotation * o.trunkOffset();
        thick = o.half.x;
        thin = o.tipRadius;
        arm = post && dot(bend, bend) > .0625;
        if (arm)
            bend += rotation * (vertical * .15);
    }
    V at(double u) const {
        if (arm)
            return root + min(1., u * 1.25) * stem + max(0., u * 5. - 4.) * bend;
        return root + u * (stem + u * bend);
    }
    double radius(double u) const {
        if (!post)
            return mix(thick, thin, u);
        // A broad casting at the foot, slender iron stem and glass housing.
        double shaft = mix(thick, arm ? .063 : .043, smooth(.09, .2, u));
        return mix(shaft, thin, arm ? smooth(.912, .97, u) : smooth(.81, .86, u));
    }
    double liftOver(const Car& car, double floor) const {
        V f(cos(car.h), 0, sin(car.h)), s(-f.z, 0, f.x);
        V centre(car.x, floor, car.z);
        double lift = 0.;
        for (int i = 0; i <= 24; ++i) {
            double u = i / 24.;
            V offset = at(u) - centre;
            double x = dot(offset, f), z = dot(offset, s);
            double edge = min({car.nose() - x, x + car.tail(), car.width() - abs(z)}) + radius(u);
            if (edge <= 0.)
                continue;
            double roof = .79 + .47 * smooth(1.76, .67, abs(x + .1)) + car.ride.pitch * x + car.ride.bank * z;
            lift = max(lift, (roof + radius(u) - offset.y) * smooth(0., .24, edge));
        }
        return lift;
    }
};

// A tapered stem against the standing trunk or the local box of a prop.
// Work in the original object frame so an existing bend affects the hit.
bool touches(const Solid& other, const Farm::Blow* hit, V p, double radius) {
    V foot = other.centre - vertical * other.half.y;
    if (hit && hit->damage > 0.) {
        double bent = hit->damage * (other.kind=="tree" ? .062 : other.stone() ? .042 : .34);
        p = foot + glm::angleAxis(-bent, hit->axis) * (p - foot);
    }
    if (other.tree()) {
        double u = clip((p.y - foot.y) / (2. * other.half.y));
        V d = p - foot - vertical * (u * 2. * other.half.y) - other.trunkOffset() * (u * u);
        double r = radius + mix(other.half.x, double(other.tipRadius), u);
        return dot(d, d) < r * r;
    }
    V delta = p - other.centre;
    V local(delta.x * other.cosine - delta.z * other.sine, delta.y,
            delta.x * other.sine + delta.z * other.cosine);
    if (other.kind == "fence")
        local.y -= clip(local.x, -other.half.x, other.half.x) * tan(other.lean);
    V gap = glm::max(glm::abs(local) - other.half, V(0.));
    return dot(gap, gap) < radius * radius;
}
} // namespace

// Sample the same shaft, arm or curved trunk for tyre contact as in the fall.
void Farm::layTree(int id, const Blow& b) {
    const auto& tree = road.world.objects[id];
    Trunk log(tree, b, b.tilt);
    int segments = log.post ? 10 : 4;
    for (int j = 0; j < segments; ++j) {
        double t = double(j) / segments, next = double(j + 1) / segments;
        V a = log.at(t), c = log.at(next), span = c - a;
        double d2 = span.x * span.x + span.z * span.z;
        if (d2 < .0001)
            continue;
        double r0 = log.radius(t), r1 = log.radius(next);
        double margin = max(r0, r1) + .36;
        for (int z = int(floor((min(a.z, c.z) - margin) / 12.)); z <= int(floor((max(a.z, c.z) + margin) / 12.));
             ++z)
            for (int x = int(floor((min(a.x, c.x) - margin) / 12.));
                 x <= int(floor((max(a.x, c.x) + margin) / 12.)); ++x)
                fallen[x + 4096 * z].push_back({a, span, r0, r1, 1. / d2});
    }
}

// Light chips fly back out of the wound. A final shear also releases
// long splinters along the grain, separate from metal or stone debris.
void Farm::shedBark(int id, const Blow& b, double speed, double amount) {
    const auto& tree=road.world.objects[id];
    const V outward=-cross(b.axis,vertical);
    const V side=cross(vertical,outward);
    const bool split=b.broken();
    const int count=split ? 23 : min(12,1+int(20.*sqrt(amount)));
    unsigned seed=uint32_t(tree.first)*2654435761u+uint32_t(10000.*b.damage);
    auto rnd=[&] { seed=seed*1664525u+1013904223u; return double(seed>>8)/16777216.; };
    const double r=tree.half.x;
    const V centre(tree.centre.x,b.strike.y,tree.centre.z);
    for(int i=0;i<count;++i){
        if(fragments.size()>=420) fragments.pop_front();
        const double s=2.*rnd()-1., splinter=split && i%3==0 ? 1. : 0.;
        V start=centre+outward*(r*.84)+side*(s*r*.69)+vertical*((rnd()-.45)*min(.36,r));
        V velocity=(outward*(.4+rnd())+side*(s*1.8)+vertical*(.25+rnd()))*min(5.,.17*speed+.6);
        V axis=normalize(side+outward*(2.*rnd()-1.)+vertical*(rnd()-.5));
        const double size=clip(r,.1,.32)*(.16+.20*rnd())*(split?1.:.64);
        // The contact solver settles the thinnest (local Y) face on
        // the ground. Long splinters should not end up standing upright.
        V shape=V(1.+2.8*splinter,.19,.34+rnd()*.29)*size;
        fragments.push_back({start,velocity,axis,shape,1.1+rnd()*.83,rnd()*20.-10.,0.,false});
    }
    source=centre+outward*r;
    if(!split)knock=max(knock,clip(.028*speed,.06,.64));
}

void Farm::startFall(int id, Blow& b) {
    const auto& world = road.world;
    const auto& tree = world.objects[id];
    auto& arc = falling[id];
    double h = 2. * tree.half.y;
    if (tree.kind=="tree" && tree.buffer==WildSurvey::buffer)
        h-=b.strike.y-(tree.centre.y-tree.half.y);
    // Moment of inertia of a linearly tapered trunk about its broken base.
    double r = tree.half.x, taper = double(tree.tipRadius) - r;
    arc.inertia = 685. * pi * h * h * h * (r * r / 3. + r * taper / 2. + taper * taper / 5.);
    bool post = tree.kind == "lamp";
    if (post) {
        // Hollow iron tube plus a concentrated mass at the lantern.
        double arm = length(tree.trunkOffset());
        double tube = arm > 0. ? 65. : 48.;
        arc.inertia = tube * h * h / 3. + 9. * (h * h + arm * arm);
    }
    // Sample the underside along the length, including the built-in lean.
    // The first ridge to meet the timber determines its final angle.
    b.restAngle = pi * .5 + .54;
    int sections = post ? 20 : max(6, int(ceil(h / .38)));
    for (int i = 1; i <= sections; ++i) {
        double u = double(i) / sections;
        if (u * h < max(.55, r * 2.))
            continue;
        double angle = pi * .5;
        for (int k = 0; k < 3; ++k) {
            Trunk log(tree, b, angle);
            V p = log.at(u);
            double floor = post ? debrisFloor(p) : road.ground(p.x, p.z);
            double clearance = p.y - floor - log.radius(u) * smooth(.18, .52, u);
            double lever = post ? max(.4, dot(p - b.base, cross(b.axis, vertical))) : u * h;
            angle = clip(angle + clearance / lever, .66, pi * .5 + .54);
        }
        b.restAngle = min(b.restAngle, angle);
    }
    arc.groundAngle = b.restAngle;
    // Gather nearby static objects once, only when a trunk actually breaks.
    V end = b.base + cross(b.axis, vertical) * h;
    double margin = length(tree.trunkOffset()) + r + .65 + (tree.kind=="tree" ? 1.35 : 0.);
    V lo = glm::min(b.base, end) - V(margin), hi = glm::max(b.base, end) + V(margin);
    for (int z = int(floor(lo.z / 12.)); z <= int(floor(hi.z / 12.)); ++z)
        for (int x = int(floor(lo.x / 12.)); x <= int(floor(hi.x / 12.)); ++x) {
            auto cell = world.cells.find(x + 4096 * z);
            if (cell == world.cells.end())
                continue;
            for (int key : cell->second) {
                if (key == id)
                    continue;
                const auto& o = world.objects[key];
                if (o.cargo >= 0 || o.overhead() || o.jetty() || o.kind == "gravel" || o.kind == "rope")
                    continue;
                double reach = hypot(o.half.x, o.half.z) + (o.tree() ? length(o.trunkOffset()) : 0.);
                if (o.centre.x + reach < lo.x || o.centre.z + reach < lo.z ||
                    o.centre.x - reach > hi.x || o.centre.z - reach > hi.z ||
                    o.centre.y - o.half.y > b.base.y + h || o.centre.y + o.half.y < b.base.y - .6 * h)
                    continue;
                arc.neighbours.push_back(key);
            }
        }
    auto& list = arc.neighbours;
    sort(list.begin(), list.end());
    list.erase(unique(list.begin(), list.end()), list.end());
}

void Farm::releaseSupport(int id) {
    auto group = supported.find(id);
    if (group == supported.end())
        return;
    for (int key : group->second) {
        auto& arc = falling.at(key);
        auto& log = impacts.at(key);
        arc.support = -1;
        log.restAngle = arc.groundAngle;
        log.spin = 0.;
        wake(key, log);
    }
    supported.erase(group);
}

void Farm::nudgeTrunks(Car& car) {
    if (falling.empty() || !car.ride.active)
        return;
    double speed = hypot(car.v, car.vy);
    if (speed < .08)
        return;
    for (auto& [id, arc] : falling) {
        auto& b = impacts.at(id);
        const auto& o = road.world.objects[id];
        double h = 2. * o.half.y;
        if (abs(car.x-b.base.x)>h+4. || abs(car.z-b.base.z)>h+4.) continue;
        if (o.kind=="tree" && o.buffer==WildSurvey::buffer) {
            // Carry the first contact through the fall. Losing the static
            // collider must not let the bonnet pass through the moving wood.
            Trunk log(o,b,b.tilt);
            V f(cos(car.h),0.,sin(car.h)), s(-f.z,0.,f.x);
            V centre(car.x,car.ride.y,car.z);
            double worst=0., closing=0.;
            V normal(0.);
            const int segments=int(ceil(h/clip(1.2*o.half.x,.1,.32)));
            for (int i=0;i<=segments;++i) {
                const double u=double(i)/segments;
                const V p=log.at(u), local=p-centre;
                const double r=log.radius(u);
                if(local.y>1.32+r || local.y<.20-r)continue;
                const double x=dot(local,f), z=dot(local,s);
                const double roof=.76+.48*smooth(1.7,.61,abs(x+.12));
                if(local.y>roof+r)continue;
                const V separation=f*(clip(x,-car.tail(),car.nose())-x)+s*(clip(z,-car.width(),car.width())-z);
                const double d=length(separation);
                if(d<1.e-5 || r-d<=worst) continue;
                const V n=separation/d;
                const V velocity=b.velocity+cross(b.axis*b.spin,p-b.base);
                const double approach=dot(velocity-f*car.v-s*car.vy,n);
                if(approach<=0.)continue;
                closing=min(approach,speed);
                worst=r-d;
                normal=n;
            }
            if(worst>0.) {
                const double back=min(.14,worst);
                car.x+=back*normal.x;
                car.z+=back*normal.z;
                car.v+=closing*dot(normal,f);
                car.vy+=closing*dot(normal,s);
                car.shake=max(car.shake,clip(.047*closing));
            }
            continue;
        }
        if (arc.support<0 || b.moving) continue;
        Trunk log(o, b, b.tilt);
        double lift = log.liftOver(car, car.ride.y);
        if (lift <= .002)
            continue;
        // A stem propped on another tree can ride over the bonnet again.
        // Bound the horizontal impulse by the effective mass at mid-span.
        double mass = arc.inertia / (.36 * h * h);
        double loss = min(.48, mass / (mass + car.impactMass)) * smooth(.0, .28, lift);
        car.v *= 1. - loss;
        car.vy *= 1. - loss;
        car.shake = max(car.shake, clip(speed * loss * .065));
        source = V(car.x, car.ride.y + .65, car.z);
        knock = max(knock, clip(.06 * speed * loss));
        // The sleeping test runs before the next integration step. Register
        // contact now so it cannot send the same trunk straight back to rest.
        b.lift = lift;
        b.velocity.y = 0.;
        b.age += stepTime;
        wake(id, b);
    }
}

void Farm::moveTrunk(int id, Blow& b, const Car& car, double dt, double wet) {
    const auto& item = road.world.objects[id];
    auto& arc = falling.at(id);
    double previous = b.tilt, oldLift = b.lift, oldY=b.base.y;
    // A broken base can ride over the roof while the tip still meets the ground.
    auto limit = [&] {
        if (b.lift <= 0. || arc.support >= 0)
            return b.restAngle;
        return b.restAngle + min(.46, atan2(b.lift, 2. * item.half.y));
    };
    if (arc.support < 0 && b.tilt < limit()) {
        double gravity = item.kind == "lamp" ? 1.38 * 9.81 / (2. * item.half.y) :
                         item.kind=="tree" ? 1.96 * 9.81 / max(2.,2.*item.half.y) : 3.6;
        b.spin += dt * gravity * sin(b.tilt);
    }
    b.tilt = min(limit(), b.tilt + dt * b.spin);
    double floor = car.ride.active ? car.ride.y : road.ground(car.x, car.z);
    const bool cut=item.kind=="tree" && item.buffer==WildSurvey::buffer;
    if (cut && arc.bumper && arc.support<0) {
        // The severed end slides away as the remaining fibres pull taut.
        // Never teleport the entire tree to roof height. Ground contact
        // and neighbouring stems can stop the fall independently.
        const V along=cross(b.axis,vertical);
        const double travel=max(0.,dot(b.base-item.centre,along));
        const double speed=max(0.,dot(b.velocity,along));
        const double step=min(max(0.,1.35-travel),speed*dt);
        b.base+=along*step;
        // When the severed butt slides uphill the high side of the
        // ground takes its weight gradually. Sample the actual terrain
        // along its path before recalculating the final resting angle.
        const double contact=road.ground(b.base.x,b.base.z)+item.half.x;
        const double slide=smooth(0.,2.*item.half.x,travel+step);
        b.base.y=max(b.base.y,mix(b.strike.y,contact,slide));
        b.velocity=along*max(0.,speed-dt*(16.+7.*speed));
        if(step<.0001 || travel+step>=1.35) {
            arc.bumper=false;
            b.velocity=V(0.);
            // The butt has moved on the slope. Resample the resting
            // angle and candidates about the new pivot, just once.
            arc.neighbours.clear();
            startFall(id,b);
        }
    } else if (arc.bumper && !cut) {
        // A frontal strike folds the post away under the sill. A post
        // falling onto a different car can still land on the roof.
        V forward(cos(car.h), 0., sin(car.h)), side(-forward.z, 0., forward.x);
        V dir = cross(b.axis, vertical);
        V centre = V(car.x, floor, car.z) + forward * car.centre();
        V delta = centre - b.base;
        double half = .5 * (car.nose() + car.tail());
        if (abs(dot(delta, forward)) > half + .27 || abs(dot(delta, side)) > car.width() + .27)
            arc.bumper = false;
        else if (arc.support < 0) {
            double reach = half * abs(dot(dir, forward)) + car.width() * abs(dot(dir, side));
            double travel = max(0., dot(delta, dir) + reach + .07);
            double forced = min(b.restAngle, atan2(travel, max(.14, floor + .265 - b.base.y)));
            if (forced > b.tilt) {
                double speed = dot(dir, forward * car.v + side * car.vy);
                // Constrain the angle by bumper travel, but do not inject
                // an unbounded angular impulse at the small contact radius.
                b.spin = max(b.spin, min(7., max(0., speed) / item.half.y));
                b.tilt = forced;
            }
        }
    }
    bool dropping=false;
    if (cut) {
        // The fracture height belongs to the standing stump. Once the
        // broken end clears that stump it has its own vertical motion.
        // Without this, a high strike on a slope leaves the log suspended.
        const double clear=hypot(b.base.x-item.centre.x,b.base.z-item.centre.z);
        if (!arc.bumper && arc.support<0 && clear>2.*item.half.x) {
            const double bed=road.ground(b.base.x,b.base.z)+item.half.x;
            if (b.base.y!=bed) {
                b.velocity.y-=9.81*dt;
                b.base.y=max(bed,b.base.y+b.velocity.y*dt);
                dropping=b.base.y>bed;
                if(!dropping) {
                    b.velocity.y=0.;
                    arc.neighbours.clear();
                    startFall(id,b);
                }
            }
        }
    } else {
        const double height=arc.bumper ? 0. : Trunk(item,b,b.tilt).liftOver(car,floor);
        b.velocity.y -= dt * 9.81;
        b.lift += b.velocity.y * dt;
        if (b.lift <= height) {
            b.lift = height;
            b.velocity.y = 0.;
        }
    }
    b.tilt = min(b.tilt, limit());
    sweepTrunk(id, b, previous);
    bool resting = !dropping && b.lift <= 0. && b.tilt >= b.restAngle;
    // Millimetre-scale suspension noise must not invalidate the entire
    // shadow map when stopped underneath timber.
    if (resting || oldY!=b.base.y || lround(b.tilt * 2000.) != lround(previous * 2000.) ||
        lround(oldLift * 500.) != lround(b.lift * 500.)) {
        b.age += dt;
        ++damageRevision;
    }
    if (resting && arc.support < 0)
        landTrunk(id, b, wet);
}

// Sweep in short arcs. Even a slender post between two simulation ticks
// receives a single hit. A prop already knocked loose is no longer a support.
void Farm::sweepTrunk(int id, Blow& b, double previous) {
    auto& arc = falling.at(id);
    if (arc.support >= 0 || arc.neighbours.empty())
        return;
    const auto& tree = road.world.objects[id];
    double h = tree.half.y * 2.;
    V direction = cross(b.axis, vertical);
    int spans = tree.kind == "lamp" ? 55 : max(5, int(ceil(h / .13)));
    int substeps = max(1, int(ceil((b.tilt - previous) * (h + length(tree.trunkOffset())) / .085)));
    V lift = vertical * b.lift;
    for (int n = 1; n <= substeps; ++n) {
        double angle = mix(previous, b.tilt, double(n) / substeps);
        Trunk log(tree, b, angle);
        for (int key : arc.neighbours) {
            auto it = impacts.find(key);
            const auto* hit = it == impacts.end() ? nullptr : &it->second;
            if (hit && hit->broken())
                continue;
            const auto& o = road.world.objects[key];
            for (int i = spans; i > 0; --i) {
                double u = double(i) / spans;
                if (h * u < max(.5, tree.half.x * 2.))
                    break;
                V p = log.at(u) + lift;
                if (abs(p.y - o.centre.y) > o.half.y + log.radius(u) + .1 ||
                    !touches(o, hit, p, log.radius(u)))
                    continue;
                // High contact on an upright gives more leverage than a
                // bumper strike. Spend rotational energy before the next hit.
                double speed = b.spin * length(p - b.base - lift);
                double energy = .5 * arc.inertia * b.spin * b.spin;
                double above = p.y - o.centre.y + o.half.y;
                double leverage = (o.tree() || o.kind == "lamp" || o.kind == "stake" || o.kind == "marker" || o.kind == "vinepost")
                                      ? clip(above / .6, .75, 9.)
                                      : 1.;
                double coupling = .67 * smooth(.12, .67, u) * (.41 + .59 * abs(cos(angle)));
                double work = energy * coupling * leverage;
                if (work < 1. && u < .15)
                    continue;
                auto& damage = impacts[key];
                double required = o.energy * (1. - damage.damage);
                if (work >= required && speed > .1) {
                    double remaining = max(0., energy - required / max(.001, coupling * leverage));
                    b.spin = sqrt(2. * remaining / arc.inertia);
                    fracture(key, direction, p, min(22., speed));
                    break;
                }
                if (work > 0.) {
                    if (work > damage.strongest) {
                        damage.axis = b.axis;
                        damage.strike = p;
                        damage.strongest = work;
                    }
                    damage.damage = min(.999, damage.damage + work / o.energy);
                    wake(key, damage);
                    source = p;
                    if (o.stone())
                        stoneHit = max(stoneHit, clip(speed * .039));
                    else
                        knock = max(knock, clip(speed * .045));
                }
                // The support owns the wake-up. No polling after the tree
                // comes to rest, even if the player drives to another town.
                b.restAngle = b.tilt = angle;
                b.spin = 0.;
                arc.support = key;
                if (tree.kind=="tree" && tree.buffer==WildSurvey::buffer) b.velocity=V(0.);
                supported[key].push_back(id);
                return;
            }
        }
    }
}

void Farm::landTrunk(int id, const Blow& b, double wet) {
    const auto& tree = road.world.objects[id];
    Trunk log(tree, b, b.tilt);
    V direction = cross(b.axis, vertical);
    double speed = b.spin * tree.half.y * 2.;
    V strike = log.at(.67);
    source = strike;
    knock = max(knock, clip(.036 * speed, .07, .67));
    // Only visit vegetation cells touched by the trunk on landing.
    V end = log.at(1.);
    V lo = glm::min(log.root, end) - V(2.8), hi = glm::max(log.root, end) + V(2.8);
    V flat = end - log.root;
    flat.y = 0.;
    for (int z = int(floor(lo.z / 12.)); z <= int(floor(hi.z / 12.)); ++z)
        for (int x = int(floor(lo.x / 12.)); x <= int(floor(hi.x / 12.)); ++x) {
            auto cell = road.world.vegetation.find(x + 4096 * z);
            if (cell == road.world.vegetation.end())
                continue;
            for (int key : cell->second) {
                const auto& plant = road.world.plants[key];
                auto m = plant.matrix;
                V foot = m ? V(m[12], m[13], m[14]) : road.world.flowers.at(key).root;
                double u = clip(dot(foot - log.root, flat) / max(.001, dot(flat, flat)));
                V d = log.at(u) - foot;
                double r = log.radius(u);
                double bend = smooth(r + plant.radius, r, hypot(d.x, d.z));
                if (bend < .1 || d.y < -r || d.y - r > plant.height || (pressed.size() >= 768 && !pressed.contains(key)))
                    continue;
                auto& state = pressed[key];
                state.flexible = false;
                state.bend = max(state.bend, float(bend));
                state.dx = float(direction.x);
                state.dz = float(direction.z);
                state.hold = max(state.hold, bend > .7 ? 60.f : 12.f);
                ++brushRevision;
            }
        }
    double last = -4.;
    for (int i = 1; i <= 16; ++i) {
        double u = i / 16.;
        V p = log.at(u);
        if (u * tree.half.y * 2. - last < 1.65)
            continue;
        auto water = road.water(p.x, p.z);
        double level = water.depth > .002 ? water.level : .055;
        if (p.y - log.radius(u) < level && p.y + log.radius(u) > level - .8) {
            splash(p, clip(speed * u * log.radius(u) * .43), V(0.), V(0.), level);
            last = u * tree.half.y * 2.;
        }
    }
    layTree(id, b);
    falling.erase(id);
}
} // namespace coast
