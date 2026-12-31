// Cars that stand at the kerbs of the towns. Which places are taken never changes; the nearest ones have a body.
#include "game.h"
#include "vehicle_contact.h"
#include "debris_contact.h"
#include "parking_clearance.h"
namespace coast {
// Impulse and positional correction after the player's contact and after
// the unsteered vehicles have rolled. Tumble::take absorbs these deltas
// on the next tick, including the displaced centre of a sleeping body.
static void trafficImpacts(Traffic& flow,const Car* driver,const Wreck* damage) {
    vector<Vehicle*> active;
    for (auto& o:flow.cars)
        if (o.visible && !o.racer && (o.parked || o.loose)) active.push_back(&o);
    // Only a struck or rolling car can start a chain. Include nearby
    // drivers so the second impact is resolved in the same frame.
    if (any_of(active.begin(),active.end(),[](const Vehicle* o) {
        return o->loose || dot(o->velocity,o->velocity)>.0025;
    })) {
        for (auto& o:flow.cars)
            if (o.visible && !o.racer && !o.parked && !o.loose) active.push_back(&o);
    }
    auto release=[&](Vehicle& o) {
        if (o.loose || o.parked) return;
        o.velocity=V(o.m[0])*(o.lane.detour.backing?-abs(o.speed):abs(o.speed));
        flow.release(o,o.tons(),o.frontExtent(),o.rearExtent(),o.tall);
    };
    const auto player=driver?contact::box(*driver):contact::Box{};
    vector<contact::ParkedMirrors> mirrors;
    mirrors.reserve(active.size());
    for(const auto* o:active)mirrors.emplace_back(*o,flow.lom);
    for (int iteration=0;iteration<24;++iteration) {
        double deepest=0.;
        for (size_t i=0;i<active.size();++i) for (size_t j=i+1;j<active.size();++j) {
            auto& a=*active[i];
            auto& b=*active[j];
            if (!a.loose && !b.loose && !(a.parked && b.parked) &&
                !(a.parked && dot(a.velocity,a.velocity)>.0025) &&
                !(b.parked && dot(b.velocity,b.velocity)>.0025)) continue;
            contact::Patch patch;
            bool impact=contact::between(contact::box(a),contact::box(b),patch,a.wreck.get(),b.wreck.get());
            // A residual micrometre of door contact must not mask a
            // housing hit, or it would persist until the next frame.
            if(!impact || patch.depth<.0001) {
                contact::Patch fixture;
                if(contact::mirrorClearance(a,mirrors[i],b,mirrors[j],fixture)) {
                    patch=fixture;
                    impact=false;
                } else if(!impact)continue;
            }
            const V n=patch.normal,ra=patch.point-V(a.m[3]);
            const double depth=patch.depth;
            release(a);
            release(b);
            deepest=max(deepest,depth);
            V rb=ra-(V(b.m[3])-V(a.m[3]));
            const double ia=1./a.tons(),ib=1./b.tons();
            const V shift=n*(depth/(ia+ib));
            a.m[3]-=glm::dvec4(shift*ia,0.);
            b.m[3]+=glm::dvec4(shift*ib,0.);
            a.body[3]=a.m[3];
            b.body[3]=b.m[3];
            if(!impact)continue;
            const contact::Response first(a,ra,n),second(b,rb,n);
            const double closing=first.speed-second.speed;
            if(closing<=.005) continue;
            const double impulse=1.09*closing/(first.inverse+second.inverse);
            first.apply(a,n,-impulse);
            second.apply(b,n,impulse);
            const V tangent(-n.z,0.,n.x);
            const contact::Response left(a,ra,tangent),right(b,rb,tangent);
            const double limit=impulse*mix(.31,.16,clip(flow.water));
            const double rub=clamp((left.speed-right.speed)/(left.inverse+right.inverse),-limit,limit);
            left.apply(a,tangent,-rub);
            right.apply(b,tangent,rub);
            if(closing>2.4) contact::dent(a,ra,-n,closing),contact::dent(b,rb,n,closing);
        }
        // The player has already integrated, including wheel contacts,
        // camera and recoil. Parking-space projections must respect that
        // boundary too. Alternate constraints until the chain settles.
        // Keep a 50 micron contact skin for incoming bodies so the next
        // driver's physical tick can still exchange momentum at the patch.
        if(driver) for(auto* o:active) {
            if(!o->parked && !o->loose)continue;
            contact::Patch hit;
            if(!contact::between(player,contact::box(*o),hit,damage,o->wreck.get()))continue;
            deepest=max(deepest,hit.depth);
            const bool moving=dot(o->velocity,o->velocity)>.000025 || abs(o->spin)>.005 ||
                (o->loose && length(o->loose->spin)>.005);
            const glm::dvec4 shift(hit.normal*max(0.,hit.depth-(moving?.00005:0.)),0.);
            o->m[3]+=shift;
            o->body[3]+=shift;
        }
        if (deepest<.0001) break;
    }
}

void Traffic::kerbside(double dt, V eye, const function<bool(V)>& room,const Car* driver,const Wreck* damage) {
    if (kerbs.empty() && !kerbsFound) {
        kerbsFound = true;
        // Every seven metres of the streets inside the towns, on both sides, and about every third of them is taken.
        for (const auto& w : road.ways) {
            if (w.kind <= Road::Expressway || w.kind == Road::Gravel) continue;
            for (double s = w.base + 16.; s < w.end() - 16.; s += 6.8) {
                const auto n = road.at(s);
                bool town = false;
                for (const auto& f : road.world.wild.finds) town |= f.r > 75. && hypot(n.x - f.x, n.z - f.z) < f.r * .92;
                if (!town || abs(n.k) > .022 || road.stretch(s) || road.tunnel(s, 12.) > .01) continue;
                // A parked car overhangs the lane by about half a metre.
                // Keep enough space for two cars to pass on hill streets.
                if (n.hw < 2.85 || abs(road.at(s + 3.).y - road.at(s - 3.).y) > .90) continue;
                bool mouth = false;
                for (int k : road.meetingsOf[road.indexOf(s)]) mouth |= abs(road.meetings[k].a - s) < 17. || abs(road.meetings[k].b - s) < 17.;
                if (mouth) continue;
                for (double side : {-1., 1.}) {
                    // Leave the turning room at both ends of a driveway.
                    if (any_of(w.accesses.begin(), w.accesses.end(), [&](const auto& a) {
                        return side == a.side && s + 3.5 >= a.from && s - 3.5 <= a.to;
                    })) continue;
                    const double dice = sin(s * 12.9898 + side * 78.233) * 43758.5453, r = dice - floor(dice);
                    if (r > .46) continue;
                    const double u = side * (n.hw + .48); // half on the pavement, as everybody does there
                    // Right-hand traffic: whoever parks looks the way he came.
                    kerbs.push_back({V(n.x - n.hz * u, n.y, n.z + n.hx * u), atan2(n.hz * side, n.hx * side) + (r - .23) * .13, s, u});
                }
            }
        }
    }
    if (!standsFound) {
        standsFound = true;
        for (const auto& s : road.world.wild.carParks) {
            const auto n = road.nearest(s.at.x, s.at.z, s.at.y);
            const auto q = road.at(n.s);
            Kerb k{s.at, s.yaw, n.s, -(s.at.x - q.x) * q.hz + (s.at.z - q.z) * q.hx};
            k.stand = s.use, k.seen = true;
            kerbs.push_back(k);
        }
        // In a large car park a row of empty spaces is preferable to
        // exhausting every body before the adjacent service station loads.
        // Never thin vehicles for sale, service vehicles or small forecourts.
        for (int k=0;k<int(kerbs.size());++k) {
            auto& spot=kerbs[k];
            if (spot.stand!=0) continue;
            int neighbours=0;
            for (const auto& other:kerbs)
                if (other.stand==0 && length(other.at-spot.at)<34.) ++neighbours;
            if (neighbours>=12) spot.shut=(uint32_t(k)*2654435761u >> 29) >= 2;
        }
        // The breakdown truck waits beside its office.
        for (const auto& s : road.world.wild.services) {
            if (s.kind != "vuca") continue;
            const V f(cos(s.yaw), 0., sin(s.yaw)), at = V(s.at) + f * 7.5 + V(-f.z, 0., f.x) * 6.2;
            const auto n = road.nearest(at.x, at.z, at.y);
            const auto q = road.at(n.s);
            Kerb k{at, s.yaw, n.s, -(at.x - q.x) * q.hz + (at.z - q.z) * q.hx};
            k.stand = 3, k.seen = true;
            kerbs.push_back(k);
        }
    }
    if (quiet || kerbs.empty()) return;
    const bool arrival=length(kerbEye-eye)>125.;
    if ((kerbClock -= dt) <= 0. || arrival) {
        kerbClock = .26;
        kerbEye=eye;
        // Reserve a body before a stall comes into view. This includes
        // places on the far side of a dealership we have not yet reached.
        int reserve=4;
        for (const auto& spot:kerbs) {
            if (spot.stand<0 || spot.car || spot.shut) continue;
            const double d=hypot(spot.at.x-eye.x,spot.at.z-eye.z);
            if (d>120. && d<360.) ++reserve;
        }
        // The nearest places; a car leaves its own only when it is well behind.
        vector<pair<double, int>> near_;
        for (int k = 0; k < int(kerbs.size()); ++k)
            if (const double d = hypot(kerbs[k].at.x - eye.x, kerbs[k].at.z - eye.z);
                d < 192. && d > 4.5 && (arrival || d > 120.) && !kerbs[k].shut)
                near_.push_back({d+(kerbs[k].stand<0?140.:0.), k});
        sort(near_.begin(), near_.end());
        for (auto& o : cars)
            if (o.parked && o.kerb >= 0 && hypot(o.m[3].x - eye.x, o.m[3].z - eye.z) > 215.) kerbs[o.kerb].car = false, o.kerb = -1, o.visible = false, o.wreck.reset(), o.loose.reset();
        for (const auto& [d, k] : near_) {
            auto& g = kerbs[k];
            if (g.car) continue;
            // Leave space for the next forecourt even in a busy street.
            if (g.stand<0 && count_if(cars.begin(),cars.end(),[](const auto& o){return o.parked && o.kerb<0;})<=reserve) continue;
            Vehicle* free_ = nullptr;
            for (auto& o : cars)
                if (o.parked && o.kerb < 0 && (o.kind == 1) == (g.stand == 2)) { free_ = &o; if ((int(&o - cars.data()) + k) % 3 == 0) break; }
            if (!free_ && g.stand >= 0) for (auto& o : cars) if (o.parked && o.kerb < 0) { free_ = &o; break; }
            // Under pressure only recycle a distant kerb, never a vehicle
            // still being pushed, a car for sale or a nearby visible space.
            if (!free_ && g.stand>=0) {
                double farthest=160.;
                for (auto& o:cars) {
                    if (!o.parked || o.kerb<0 || o.loose || o.wreck || kerbs[o.kerb].stand>=0) continue;
                    const double distance=length(V(o.m[3])-eye);
                    if (distance>farthest) farthest=distance,free_=&o;
                }
            }
            if (!free_) continue;
            if (!g.seen) {
                // Is there room beside the houses, the pots, the tables and whoever walks there?
                g.seen = true;
                road.world.grow(g.at.x, g.at.z);
                const V fwd(cos(g.yaw), 0., sin(g.yaw)), out(-fwd.z, 0., fwd.x);
                for (double a : {-2.3, -1.1, 0., 1.1, 2.3}) for (double b : {-.8, 0., .95}) {
                    const V at = g.at + fwd * a + out * b;
                    const double y = road.world.height(at.x, at.z);
                    g.shut |= abs(y - g.at.y) > .55 || !room(V(at.x, y, at.z));
                }
                const int i = int(floor(g.at.x / Lom::cell)), j = int(floor(g.at.z / Lom::cell));
                for (int di = -1; di <= 1; ++di) for (int dj = -1; dj <= 1; ++dj)
                    if (const auto* props = lom.around(i + di, j + dj)) for (const auto& q : *props) g.shut |= hypot(q.at.x - g.at.x, q.at.z - g.at.z) < 3.3;
                for (const auto& o : kerbs) if (&o != &g && o.car && length(o.at - g.at) < 5.6) g.shut = true;
                if (g.shut) continue;
            }
            // A previous collision may have displaced the car beside this
            // space since the static kerbs were generated.
            const auto pose=road.stand(g.at.x,g.at.z,g.yaw,g.s);
            Vehicle candidate{};
            candidate.m=pose,candidate.length=max(free_->length+abs(free_->overhang),2.22),candidate.width=max(free_->width,.99);
            candidate.tall=max(1.45,free_->tall);
            contact::Patch occupied;
            if(driver && contact::between(contact::box(*driver),contact::box(candidate),occupied))continue;
            if (any_of(cars.begin(),cars.end(),[&](const auto& other){
                return other.visible && Traffic::overlap(candidate,other)>0.;
            })) continue;
            auto& o = *free_;
            if (o.kerb>=0) kerbs[o.kerb].car=false;
            if (d>120. && g.stand>=0) --reserve;
            if (o.own.recipe < 0) o.own = o.livery;
            o.livery = g.stand == 1 && offer ? offer(k) : o.own;
            if (g.stand == 3) o.livery = {}, o.livery.recipe = 17, o.livery.paint = {.70f, .17f, .012f}, o.livery.finish = 0.;
            o.kerb = k, g.car = true, o.visible = true, o.s = g.s, o.u = g.u, o.speed = 0., o.velocity = V(0.), o.spin = 0., o.wreck.reset(), o.steer = (k % 7 - 3) * .05;
            o.m = o.body = pose;
        }
    }
    // Struck, it slides away on locked wheels until it meets a wall.
    for (auto& o : cars) {
        if (!o.parked || !o.visible) continue;
        if (o.loose) {
            roll(o,dt);
            const V at(o.m[3]);
            const auto spot=road.nearest(at.x,at.z,at.y);
            const auto q=road.at(spot.s);
            o.s=spot.s;
            o.u=(at.z-q.z)*q.hx-(at.x-q.x)*q.hz;
            o.lane.warning+=dt;
            o.lane.signal=o.loose->asleep?2:0;
            continue;
        }
        if (hypot(o.velocity.x, o.velocity.z) > 2.4) { release(o, o.tons(), o.frontExtent(), o.rearExtent(), o.tall); continue; }
        const double v = hypot(o.velocity.x, o.velocity.z), moved = hypot(o.m[3].x - o.body[3].x, o.m[3].z - o.body[3].z);
        if (v < .03 && abs(o.spin) < .02 && moved < 1e-4) continue;
        V at(o.m[3]);
        double yaw = atan2(o.m[0].z, o.m[0].x) + o.spin * dt;
        const V next = at + V(o.velocity.x, 0., o.velocity.z) * dt, ahead = v > .1 ? V(o.velocity.x, 0., o.velocity.z) / v : V(0.);
        const V tip = next + ahead * (abs(ahead.x * cos(yaw) + ahead.z * sin(yaw)) > .7 ? o.length : o.width);
        road.world.grow(tip.x, tip.z);
        if (v > .1 && !room(V(tip.x, at.y, tip.z))) {
            if (v > 2.5) lom.noises.push_back({tip, Lom::Iron, 400. * v * v, true});
            if (v > 3.) {
                const V x(cos(yaw), 0., sin(yaw)), z(-x.z, 0., x.x);
                o.metal().hit(V(clip(dot(ahead, x) * o.length, -o.length, o.length), .5, clip(dot(ahead, z) * o.width, -o.width, o.width)), V(-dot(ahead, x), 0., -dot(ahead, z)), v * .8, .8);
            }
            o.velocity *= -.22, o.spin *= .5;
        } else at = next;
        const double slow = max(0., 1. - 7.4 * dt / max(v, .05));
        o.velocity.x *= slow, o.velocity.z *= slow, o.spin *= exp(-2.6 * dt);
        const auto near_ = road.nearest(at.x, at.z, at.y);
        o.s = near_.s;
        const auto n = road.at(o.s);
        o.u = (at.x - n.x) * -n.hz + (at.z - n.z) * n.hx;
        o.m = o.body = road.stand(at.x, at.z, yaw, o.s);
    }
    partImpacts();
    trafficImpacts(*this,driver,damage);
}

void Traffic::partImpacts() {
    // A wheel or lid can hit the next vehicle, not just the player.
    // Guided traffic stays under lane control on a light tap. Parked and
    // already released cars receive the equal and opposite momentum.
    for(auto& piece:lom.bodies) {
        if(piece.panel<0 || piece.age<.14 || piece.fixed) continue;
        for(auto& o:cars) {
            if(!o.visible || o.racer || o.home) continue;
            const V at(o.m[3]),gap=piece.pos-at;
            if(dot(gap,gap)>36.) continue;
            const bool guided=!o.parked && !o.loose;
            const V velocity=guided ? V(o.m[0])*(o.lane.detour.backing?-abs(o.speed):abs(o.speed)) : o.velocity;
            const double yaw=o.spin-(o.loose?o.loose->spin.y:0.);
            const auto box=contact::box(o);
            const Cuboid hull{box.centre+V(o.m[1])*.08,glm::dmat3(o.m),
                V(o.length,max(.1,box.half.y-.08),o.width)};
            PartImpulse hit;
            if(!hitPart(piece,hull,at,velocity,yaw,o.tons(),(o.length*o.length+o.width*o.width)/3.,hit)) continue;
            if(hit.closing>1.5 && !piece.parts.empty()) lom.noises.push_back({hit.at,piece.parts[0].layer,hit.energy,false});
            if(guided && length(hit.velocity)<.55) continue;
            o.velocity=velocity+hit.velocity;
            if(o.loose) {
                o.loose->spin.y-=hit.yaw;
                if(hit.closing>.05) o.loose->asleep=false,o.loose->rest=0.;
            } else o.spin+=hit.yaw;
            if(guided) release(o,o.tons(),o.frontExtent(),o.rearExtent(),o.tall);
            if(hit.energy>900.) contact::dent(o,hit.at-at,hit.normal,sqrt(2.*hit.energy/110.));
        }
    }
}
} // namespace coast
