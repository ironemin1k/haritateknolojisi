#include "scene.h"
#include "crowd.h"
#include "garage.h"
#include <glm/gtc/quaternion.hpp>
namespace coast {
// Lay rubber at the tyre contacts, independently of the chase camera. The
// film has its own time-indexed particle track and never enters this history.
size_t Scene::drawTracks(const Frame& f, const Imprint& imprints) {
    const auto& c = f.car;
    constexpr double lifetime = 68.;
    if (f.dt > 0) {
        weatherAge += f.dt * (1. + 7. * f.clock.rain);
        // Melt snow tire tracks rapidly once snowpack/cover thaws off the ground.
        for (auto& mark : marks) {
            const int surf = int(round(mark.material.w)) >> 16;
            if (surf == WheelContact::Snow) {
                const double cover = f.clock.cover(mark.to.y);
                if (cover < .28)
                    mark.washed = float(min(1., mark.washed + f.dt * (2.4 + 5.8 * (1. - cover / .28))));
            }
        }
        erase_if(marks, [](const Track& m) { return m.washed >= .995f; });
        for (int w = 0; w < 4; w++) {
            auto& contact = tread[w];
            double soil = c.wheelDirt[w], wet = c.wheelWater[w];
            const auto& patch = c.patch[w];
            double load = clip(min(c.ride.load[w],c.ride.support[w]));
            // Ribbons cannot follow the height field once a later wheel
            // re-cuts it. Inside the terrain renderer the surface itself carries
            // the snow, mud, sand and pressed vegetation at all sink depths.
            const bool carved = road.world.wild.ground.covers(c.x,c.z) &&
                patch.material != WheelContact::Asphalt && patch.material != WheelContact::Water;
            if (carved || load <= .025 || c.ride.airborne() || patch.water > .025 || patch.deck >= 0 ||
                patch.mire > .075 || patch.sink > .016) {
                contact = {};
                continue;
            }
            double brake = c.skid(w), spin = clip(c.drive[w].spin), side = c.scrub(w);
            double slip = max({brake, spin, side});
            double travel = hypot(c.v-c.r*c.trackOffset(w), c.vy+c.r*c.axle(w));
            double imprint = clip(patch.snow*.64 + 10.*patch.sink + .42*patch.carry + .15*patch.coating);
            double intensity = clip(slip + soil*(w>=2 ? .42 : .18)*smooth(2.,12.,travel));
            intensity *= mix(1.,.2+.56*soil,wet);
            intensity = load*max(intensity,imprint*smooth(.07,1.25,travel));
            if (intensity < .055) {
                contact = {};
                continue;
            }
            // Use the same two horizontal contact coordinates as terrainContacts.
            V point = V(c.x,0.,c.z) + V(cos(c.h),0.,sin(c.h))*c.axle(w)
                      + V(-sin(c.h),0.,cos(c.h))*c.trackOffset(w);
            double heading = c.h + atan2(c.vy+c.r*c.axle(w), c.v-c.r*c.trackOffset(w));
            V delta = point - contact.point;
            double span = hypot(delta.x,delta.z);
            bool soft = patch.sink > .005 || soil > .15;
            if (contact.valid && span < (soft ? .235 : .38))
                continue;
            // Sample each shoulder on the exact 3D displaced skin + carved rut floor.
            auto surfaceAt = [&](double x, double z, double refY) {
                double top;
                return road.deck(x, z, refY + .6, top) ? top : road.skin(x, z) - max(0., imprints.depth(x, z));
            };
            auto project = [&](V& p, double yaw, double width) {
                V edge = V(-sin(yaw),0.,cos(yaw))*width;
                double left = surfaceAt(p.x-edge.x,p.z-edge.z,p.y);
                double right = surfaceAt(p.x+edge.x,p.z+edge.z,p.y);
                p.y = .5*(left+right)+.006;
                return .5*(right-left);
            };
            double width = (c.wide() ? .165 : .139) + .44*patch.sink;
            double rise = project(point,heading,width);
            double phase = 0.;
            double sand = max(patch.sand,patch.sandShare*patch.carry);
            if (contact.valid && span < 10. && abs(point.y-contact.point.y)<span*.65+.1 &&
                abs(angle(heading-contact.heading)) < .95) {
                int pieces = int(ceil(span/(soft ? .39 : .82)));
                glm::vec4 from(contact.point,contact.heading);
                double fromWidth = contact.width, fromRise = contact.rise;
                phase = contact.phase;
                int surface = patch.material;
                if (surface==WheelContact::Asphalt && patch.carry>.2)
                    surface = patch.sandShare>.5 ? WheelContact::Sand : WheelContact::Mud;
                int action = slip < .09 ? 0 : brake >= max(side,spin) ? 1 : spin >= side ? 2 : 3;
                // Preserve exact material and action boundaries through interpolation.
                // The lower byte holds two 4-bit sand weights for the shader.
                int style = (surface<<16) | (action<<14) | (int(round(63.*slip))<<8);
                int fromSand = int(round(15.*contact.sand));
                for (int k=1; k<=pieces; ++k) {
                    double t = double(k)/pieces;
                    V next = glm::mix(contact.point,point,t);
                    double yaw = contact.heading + angle(heading-contact.heading)*t;
                    double toWidth = mix(contact.width,width,t);
                    double toRise = k==pieces ? rise : project(next,yaw,toWidth);
                    glm::vec4 to(next,yaw);
                    double cycles = length(V(to)-V(from))/.104;
                    int toSand = int(round(15.*mix(contact.sand,sand,t)));
                    float packed = float(style | (fromSand<<4) | toSand);
                    Track segment{from,to,glm::vec4(4.+toWidth,toRise,.45*(contact.pressure+intensity),packed),
                                  glm::vec4(phase,cycles,fromWidth,fromRise),weatherAge};
                    if (marks.size() >= maxMarks)
                        marks.pop_front();
                    marks.push_back(segment);
                    from = to;
                    fromWidth = toWidth;
                    fromRise = toRise;
                    fromSand = toSand;
                    phase += cycles;
                    phase -= floor(phase);
                }
            }
            contact = {point,heading,intensity,true,phase,width,rise,sand};
        }
        while (!marks.empty() && weatherAge - marks.front().born >= lifetime)
            marks.pop_front();
    }
    auto& at = streams.at("dust.aAt");
    auto& vel = streams.at("dust.aVel");
    auto& kind = streams.at("dust.aKind");
    size_t active = 0;
    auto& prints = streams.at("dust.aPrint");
    for (const auto& mark : marks) {
        V delta = V(mark.to) - f.pose.pos;
        double distance2 = dot(delta, delta);
        if (distance2 > 110. * 110.)
            continue;
        // A fresh rut can cross an older patch of rubber at a material boundary.
        if (distance2 < 46. * 46.) {
            const auto centre = .5f * (mark.to + mark.from);
            if (imprints.depth(centre.x, centre.z) > .016 ||
                imprints.depth(mark.from.x, mark.from.z) > .016 ||
                imprints.depth(mark.to.x, mark.to.z) > .016) continue;
        }
        // The film's original spray, leaves and sparks occupy [480,884).
        size_t index = active < 480 ? active : active + 404;
        ++active;
        at[index] = mark.from;
        vel[index] = mark.to;
        prints[index] = mark.imprint;
        kind[index] = mark.material;
        kind[index].z *=
            float((1.-mark.washed) * smooth(lifetime, 28., weatherAge - mark.born) * smooth(110. * 110., 75. * 75., distance2));
    }
    printSlots = active > 480 ? active+404 : active;
    return active;
}
void Scene::dust(const Frame& f, const Traffic& traffic, int viewer) {
    if (f.live) {
        for (const auto& p : traffic.lom.puffs)
            if (p.snow) spray.snowBurst(p.at, p.vel, p.size, p.life, p.strength);
            else if (p.earth) spray.burst(p.at, p.vel, p.strength);
            else if (puffs_.size() < 160) puffs_.push_back({p.at, p.vel, p.size, p.life, p.strength, f.t});
        const_cast<Traffic&>(traffic).lom.puffs.clear();
        erase_if(puffs_, [&](const Puffed& p) { return f.t - p.born > p.life || p.born > f.t; });
    }
    auto& at = streams.at("dust.aAt");
    auto& vel = streams.at("dust.aVel");
    auto& kind = streams.at("dust.aKind");
    bool discontinuity = trail.empty() || f.car.placement != trail.back().second.placement ||
                         f.car.sferza != trail.back().second.sferza || f.car.wheels != trail.back().second.wheels ||
                         f.t < trail.back().first || f.t - trail.back().first > .15 ||
                         length(f.car.pos - trail.back().second.pos) > 10.;
    if (!f.live) {
        marks.clear();
        weatherAge = 0;
    }
    if ((f.live && discontinuity) || (!f.live && (f.cut || !trail.empty()))) {
        trail.clear();
        tread = {};
        fill(born.begin(), born.end(), -1);
        fill(kind.begin(), kind.end(), glm::vec4(0));
    }
    if (f.live && f.dt > 0) {
        trail.push_back({f.t, f.car});
        while (trail.size() > 2 && trail.front().first < f.t - 3)
            trail.pop_front();
    }
    // The surface shader interpolates three pieces of the actual driven
    // path instead of anchoring a wake to the current heading.
    auto past = [&](double t, Car& c) {
        if (t < 0)
            return false;
        if (!f.live) {
            return false;
        }
        for (auto it = trail.rbegin(); it != trail.rend(); ++it)
            if (it->first <= t) {
                c = it->second;
                return true;
            }
        return false;
    };
    struct Stream {
        int type, side, count, rate;
    };
    constexpr Stream particles[] = {{3, -1, 240, 30}, {3, 1, 240, 30}, {0, -1, 150, 48},
                                    {0, 1, 150, 48},  {1, 0, 64, 22},  {2, 0, 40, 80}};
    // Keep the fixed smoke slots stable as the visible number of marks varies.
    // The first 480 film slots are reused in live play before extending the buffer.
    int base = 0;
    printSlots = 0;
    size_t trackCount = f.live ? drawTracks(f, traffic.prints) : 0;
    if (f.live && trackCount < 480)
        fill(kind.begin() + trackCount, kind.begin() + 480, glm::vec4(0, 0, 0, 1));
    for (auto st : particles) {
        if (f.live && (st.type == 3 || (st.type == 1 && f.car.stance.on))) { // leaves and earth of the festival's cars: see spray.h
            base += st.count;
            continue;
        }
        int top = int(floor(f.t * st.rate));
        for (int i = 0; i < st.count; i++) {
            int n = top - ((top - i) % st.count + st.count) % st.count, slot = base + i;
            if (born[slot] == n)
                continue;
            born[slot] = n;
            double t = double(n) / st.rate;
            kind[slot] = glm::vec4(0, 0, 0, 1);
            Car c;
            if (!past(t, c))
                continue;
            if (c.ride.airborne())
                continue;
            auto r = [&](int x) {
                double h = sin((n * 1.37 + x * 17.1 + st.side * 5.3 + st.type * 91) * 127.1 + 311.7) * 43758.5453;
                return h - floor(h);
            };
            double side = st.side     ? st.side
                          : r(1) < .5 ? -1
                                      : 1,
                   v = abs(c.v), X = cos(c.h), Z = sin(c.h), go = c.v * .16;
            double rear = c.stance.on ? -c.axle(2) : c.sferza ? 1.34 : 1.35, track = c.stance.on ? c.trackOffset(3) : c.wide() ? .87 : c.sferza ? .825 : .84;
            double x = c.x - X * rear - Z * side * track, z = c.z - Z * rear + X * side * track, y = c.pos.y;
            double dark = road.tunnel(c.s, 5),
                   town = 0.;
            int wheel = side < 0 ? 2 : 3;
            if (f.live && st.type == 0 && max(c.scrub(wheel - 2), c.skid(wheel - 2)) > .1 &&
                (max(c.scrub(wheel), c.skid(wheel)) < .1 || n % 2 == 0))
                wheel -= 2;
            if (st.side && c.ride.load[wheel] < .02)
                continue;
            double wet = c.wheelWater[wheel];
            if (st.type == 3) {
                Car was;
                if (!past(t - 1. / st.rate, was) || was.ride.airborne() || was.ride.load[st.side < 0 ? 2 : 3] < .02)
                    continue;
                if (was.sferza != c.sferza || was.wheels != c.wheels)
                    continue;
                double ax = was.x - cos(was.h) * rear - sin(was.h) * side * track,
                       az = was.z - sin(was.h) * rear + cos(was.h) * side * track;
                double d = hypot(x - ax, z - az);
                if (d < .02 || d > 4)
                    continue;
                double bite = clip(abs(c.slip) * 4 - .5) * smooth(2, 6, v) + (c.locked ? .8 * smooth(2, 8, v) : 0) +
                              clip(c.brake - .85) * 2 * smooth(6, 16, v);
                at[slot] = {(x + ax) / 2, (y + was.pos.y) / 2 + .045, (z + az) / 2, t};
                vel[slot] = {(x - ax) / d, 0, (z - az) / d, d * .5 + .001};
                kind[slot] = {3, r(6), bite * .8 < .05 ? 0 : clip(bite * .8, 0, .8) * (1. - wet * .85), 8};
            } else if (st.type == 0) {
                if (wet > .04 && v > 2. && r(9) < smooth(.04, .32, wet)) {
                    auto pt =
                        c.frame * glm::dvec4(c.axle(wheel), c.ride.travel[wheel] + .065, c.trackOffset(wheel), 1.);
                    double plume = smooth(2., 34., v), fan = side * (.35 + 1.25 * r(2)) * plume;
                    double wake = -c.v * (.13 + r(3) * .09);
                    double strength = wet * smooth(2., 19., v) * (c.wide() ? 1.12 : 1.) * (.19 + .32 * r(4));
                    at[slot] = {pt.x, pt.y, pt.z, t};
                    vel[slot] = {X * wake - Z * fan, .7 + plume * 2.9 * r(5), Z * wake + X * fan, .52 + .71 * r(6)};
                    kind[slot] = {c.patch[wheel].mud > .12 || c.patch[wheel].mire > .05 ? -2 : -1, r(7), strength, .27 + .50 * plume};
                    continue;
                }
                double w = road.at(c.s).hw,
                       rim = smooth(w - 1.5, w - .5, abs(c.u + side * track)) * smooth(12, 35, v);
                double slide = clip(abs(c.slip) * 2.6 - .22) + (c.locked ? .6 * smooth(4, 12, v) : 0);
                if (f.live)
                    slide = max({slide, c.skid(wheel), c.scrub(wheel)}) * (1. - .8 * c.wheelDirt[wheel]);
                double dust = c.wheelDirt[wheel];
                rim = max(rim, dust * smooth(3, 19, v) * 1.45);
                double thick = clip((.05 * smooth(18, 55, v) + rim * .34) * (1 - .6 * town) * (1 - .7 * dark) +
                                        clip(slide, 0, 1.2) * .62 + clip(c.brake - .8) * smooth(8, 20, v) * .07,
                                    0, .8);
                at[slot] = {x, y + .12, z, t};
                vel[slot] = {X * go * 2 + (r(2) - .5) * 2 - Z * side * 1.2, .2 + r(3) * .6,
                             Z * go * 2 + (r(4) - .5) * 2 + X * side * 1.2, .55 + r(5) * .45};
                kind[slot] = {0, r(6), thick * (.6 + r(7) * .6), 1.65 + 1.4 * smooth(.3, .6, thick)};
                if (f.live) {
                    auto pt =
                        c.frame * glm::dvec4(c.axle(wheel), c.ride.travel[wheel] + .085, c.trackOffset(wheel), 1.);
                    at[slot] = {pt.x, pt.y, pt.z, t};
                    kind[slot].x = .25;
                    // A locked tyre dissipates less energy as it slows. Keep drifting and burnout plumes intact.
                    double lockup = smooth(.18, .78, c.brakes[wheel].slip) * (1. - dust);
                    double power = smooth(3., 31., v);
                    kind[slot].z *= float(1. - lockup * (.86 - .44 * power));
                    kind[slot].w *= float(1. - lockup * (.76 - .28 * power));
                    vel[slot].x += float(.68 * c.air.wind.x);
                    vel[slot].z += float(.68 * c.air.wind.z);
                }
            } else if (st.type == 1) {
                at[slot] = {x + (r(2) - .5) * 1.6, y + .04, z + (r(4) - .5) * 1.6, t};
                vel[slot] = {X * go * 1.6 + (r(2) - .5) * 5, 1.2 + r(3) * 3.2, Z * go * 1.6 + (r(4) - .5) * 5,
                             .035 + r(5) * .035};
                kind[slot] = {1, r(6), r(8) < .75 * (1 - dark) * (1. - wet) && smooth(14, 32, v) > .3 ? 1 : 0, 2.8};
            } else {
                double a = c.u < 0 ? -1 : 1;
                at[slot] = {c.x + X * 1.6 - Z * a, y + .25 + r(3) * .3, c.z + Z * 1.6 + X * a, t};
                if (f.live)
                    at[slot] = {c.x + c.scrapePoint.x, y + .16 + r(3) * .22, c.z + c.scrapePoint.z, t};
                vel[slot] = {X * c.v * .55 + (r(2) - .5) * 5, 1 + r(5) * 3.4, Z * c.v * .55 + (r(4) - .5) * 5, 1};
                double intensity = f.live ? c.sparks : c.scrape;
                kind[slot] = {2, r(6), intensity > .12 && r(7) < intensity * 1.6 ? 1 : 0, .35 + r(8) * .3};
            }
        }
        base += st.count;
    }
    if (trackCount > 480)
        base += int(trackCount - 480);
    activeDust = base;
    if (!f.live)
        return;
    // Divide the actual burning volume among the outlets. Both the jet
    // and its end-on halo are depth tested in the existing particle pass.
    const auto& engine = f.car;
    const auto& mount=engine.stance;
    const int model=f.livery.recipe;
    const int cylinders=model>=0 && model<int(catalogue().size()) ? catalogue()[model].cylinders : 4;
    const int outlets=cylinders ? (mount.on?mount.pipes:f.sferza?2:1) : 0;
    auto tipAt=[&](int i) {
        if(mount.on) return mount.pipe[i];
        if(f.sferza) return vec(assets.db.at("sferza").at("exhaust")[i]);
        return V(-2.3,.62,0.);
    };
    auto direction=[&](int i) {
        return mount.on && length(mount.pipeAxis[i])>.8 ? mount.pipeAxis[i] : V(-1.,0.,0.);
    };
    if(outlets && engine.ignition==Car::Running && engine.coupled && engine.tailFlameL>.012) {
        const double radius=cbrt(.00016*engine.tailFlameL/outlets);
        for(int i=0;i<outlets && activeDust+6146<=at.size();++i) {
            const V axis=normalize(V(engine.body*glm::dvec4(direction(i),0.)));
            const V nozzle=V(engine.body*glm::dvec4(tipAt(i),1.))+.014*axis;
            if(length(nozzle-f.pose.pos)>42.) continue;
            for(int mode=6;mode<=7;++mode) {
                if(mode==6 && length(cross(axis,normalize(f.pose.pos-nozzle)))<.05) continue;
                const size_t slot=activeDust++;
                at[slot]={nozzle.x,nozzle.y,nozzle.z,f.t};
                vel[slot]={axis.x,axis.y,axis.z,radius};
                kind[slot]={mode,(engine.afterfires+13*i)%97,clip(.55+engine.tailFlameL*.12),1.};
            }
        }
    }
    // A wet, cool pipe shows condensate. Hot dry pipes mainly refract the background.
    // Reconstruct the plume from historical body poses, including banking and suspension.
    const double cool=smooth(22.,-2.,f.clock.temperature(engine.pos.y));
    if(outlets && length(engine.pos-f.pose.pos)<55.) {
        constexpr double rate=24.;
        const double now=floor(f.t*rate);
        for(int j=0;j<36 && activeDust+6144+outlets<at.size();++j) {
            const double n=now-j,t=n/rate;
            Car c;
            if(!past(t,c)) break;
            if(c.ignition!=Car::Running || c.rpm<150. || c.stance.pipes!=engine.stance.pipes) continue;
            const double wet=clip(.90*cool+.43*smooth(695.,375.,c.headerK)+.16*f.clock.rain);
            const double flux=clip(c.exhaustFlow*8.+c.throttle*.36);
            const double strength=wet*(.37+.29*flux)*mix(1.,.12,smooth(2.,17.,abs(c.v)))/sqrt(double(outlets));
            if(strength<.013) continue;
            for(int i=0;i<outlets;i++) {
                auto random=[&](double x){double z=sin(n*12.9898+x*78.233+i*37.7)*43758.5453;return z-floor(z);};
                const double pulse=sin(t*c.rpm/60.*cylinders*pi+i*pi*.5);
                const V axis=normalize(V(c.body*glm::dvec4(direction(i),0.)));
                const V atPipe=V(c.body*glm::dvec4(tipAt(i),1.))+.022*axis;
                const V drift=c.air.wind*.14+V(c.frame[0])*(.32*c.v)+V(random(2)*.24-.12,.19+.18*random(3),random(4)*.24-.12);
                const V speed=axis*(.78+.37*random(1)+1.7*flux+.14*pulse)+drift;
                const auto slot=activeDust++;
                at[slot]={atPipe.x,atPipe.y,atPipe.z,t};
                vel[slot]={speed.x,speed.y,speed.z,.13+.095*random(5)+.058*flux};
                kind[slot]={.401,random(6),strength,.56+.46*wet+.26*random(7)};
            }
        }
    }
    if (f.clock.water > .03 || traffic.weather.active) {
        for (auto& car : traffic.cars) {
            if (!car.visible || abs(car.speed) < 4 || length(V(car.m[3]) - f.pose.pos) > 75 ||
                activeDust >= base + 320)
                continue;
            double wet = traffic.wet(car.s);
            if (wet < .05)
                continue;
            for (int i = 0; i < 32; i++) {
                double k = i % 2 ? 1. : -1., jitter = .5 + .5 * sin(i * 13.5);
                double age = fmod(f.t * 1.9 + (i / 2 + jitter * .3) / 16., 1.);
                V p = V(car.m[3]) - V(car.m[0]) * (car.length * .63 + age * abs(car.speed) * .44) +
                      V(car.m[2]) * (k * (car.width * .79 + age * .76)) + V(0, .13 + age * .49, 0);
                size_t slot = activeDust++;
                // The drift gives the puff its length along the road, the start makes up for it.
                const V wake = -V(car.m[0]) * (abs(car.speed) * .12);
                p -= wake * ((1. - exp(-age * .58 * 1.7)) / 1.7);
                at[slot] = {p.x, p.y, p.z, f.t - age * .58};
                vel[slot] = {wake.x, 0., wake.z, .84 + jitter * .28};
                kind[slot] = {-1, jitter, wet * smooth(4., 18., abs(car.speed)) * .42, .58};
            }
        }
    }
    // Use the existing particle batch, retaining the rain budget. Query
    // history in time order once for all four tyre contact points.
    // Above the freezing level the same cloud lets flakes fall, with a belt of sleet between.
    for (const auto& b : traffic.slope.billows) {
        if (activeDust + 6144 >= at.size()) break;
        if (length(f.pose.pos - b.pos) > 900.) continue;
        const size_t slot = activeDust++;
        at[slot] = {b.pos.x, b.pos.y, b.pos.z, f.t - b.age};
        vel[slot] = {0., 0., 0., b.size};
        kind[slot] = {b.snow ? .4 : .25, b.spin, b.density, b.life};
    }
    for (const auto& b : puffs_) {
        if (activeDust + 6144 >= at.size()) break;
        const size_t slot = activeDust++;
        at[slot] = {b.at.x, b.at.y, b.at.z, b.born}, vel[slot] = {b.vel.x, b.vel.y, b.vel.z, b.size}, kind[slot] = {.25, fmod(b.born * 7.3 + b.at.x, 1.), b.strength, b.life};
    }
    const double flaked = f.live ? f.clock.flakes(f.pose.pos.y) : 0.;
    // Nothing falls under a vault: the curtain stays behind at the mouth.
    const double roof = f.live && !road.below(f.car) ? road.tunnel(f.car.s, 7.) : 0.;
    const double rainWeight = sqrt(f.clock.rain * (1. - flaked)) * (1. - roof), snowWeight = sqrt(max(f.clock.snowfall, f.clock.rain * flaked)) * (1. - roof);
    const int drops = int(6144 * min(1.,rainWeight+snowWeight));
    size_t available = at.size() - size_t(drops);
    if (f.live)
        for (const auto& spill : traffic.farm.spills) {
            V p = spill.centre();
            if (activeDust >= available || length(f.pose.pos - p) > 85.)
                continue;
            double radius = spill.radius();
            p.y += dot(spill.slope, p - spill.start);
            size_t patch = activeDust++;
            at[patch] = {p.x, p.y, p.z, 0.};
            vel[patch] = {radius, spill.slope.x, radius, spill.slope.z};
            kind[patch] = {8., spill.start.x, spill.life, smooth(0., .3, spill.head)};
            if (spill.head <= 0.)
                continue;
            V side(-spill.dir.z, 0, spill.dir.x);
            double speed = sqrt(19.62 * spill.head);
            // Span the gap between the receding waterline and the paving
            // with a continuous stream. Use the same budget as the spray.
            const auto& basin = road.world.objects[spill.pool];
            const auto& level = traffic.farm.impacts.at(spill.pool);
            V radial = spill.start - basin.centre;
            radial.y = 0.;
            V origin = basin.centre + normalize(radial) * (basin.half.x - .065);
            origin.y += level.pressure - level.lift + .004;
            double head = smooth(0., .25, spill.head);
            V end = spill.start + spill.dir * (.14 + .17 * speed);
            end.y += max(-.016, dot(end - spill.start, spill.slope));
            // Stop the sheet at the bumper. Only fine spray reaches the
            // sides of a car parked against the opening.
            const auto& vehicle = f.car;
            V ahead(cos(vehicle.h), 0, sin(vehicle.h)), across(-ahead.z, 0, ahead.x);
            double reach = 1.;
            if (abs(vehicle.pos.y - spill.start.y) < 1.4) {
                for (int k = 1; k <= 16; ++k) {
                    V sample = origin + (end - origin) * (k / 16.) - vehicle.pos;
                    double x = dot(sample, ahead);
                    if (x >= -vehicle.tail() && x <= vehicle.nose() && abs(dot(sample, across)) < vehicle.width()) {
                        reach = k / 16.;
                        break;
                    }
                }
            }
            end.x = mix(origin.x, end.x, reach);
            end.z = mix(origin.z, end.z, reach);
            double yaw = atan2(radial.z, radial.x);
            double width = basin.half.x * sin(pi / (basin.building == -101 ? 16. : 20.));
            auto node = [&](double u) {
                V q = origin + (end - origin) * u;
                q.y = mix(origin.y, end.y, u * u);
                // Widen with radius so adjacent cuts feed a single fan.
                double bank = (1.27 + .92 * u + .065 * u * sin(f.t * 9. - u * 5. + yaw));
                return glm::vec4(q, width * bank * (.88 + .12 * head));
            };
            if (available - activeDust >= 8)
                for (int n = 0; n < 8; ++n) {
                    size_t k = activeDust++;
                    at[k] = node(n * .125);
                    vel[k] = node((n + 1) * .125);
                    kind[k] = {9., n * .125, (.41 + .27 * reach) * smooth(0., .057, spill.head), yaw};
                }
            for (int j = 0; j < 24 && activeDust < available; ++j) {
                double seed = .5 + .5 * sin(j * 124.81 + spill.start.z);
                double age = fmod(spill.age + j * (.52 / 24.), .52);
                if (age > spill.age)
                    continue;
                V pos = end + side * ((2. * seed - 1.) * width);
                V jet = spill.dir * (speed * reach * (.21 + .28 * seed)) + side * ((1.57 - reach) * sin(j * 17.));
                size_t k = activeDust++;
                at[k] = {pos.x, pos.y + spill.head * (.13 + .34 * seed), pos.z, f.t - age};
                vel[k] = {jet.x, .27 + 1.1 * sin(j * 34.4), jet.z, .065 + .062 * seed};
                kind[k] = {-3., seed, .65 * smooth(0., .17, spill.head), .52};
            }
        }
    for (const auto& wave : traffic.farm.splashes) {
        if (wave.age > .77 || length(f.pose.pos - wave.point) > 80.)
            continue;
        bool hull = dot(wave.outward, wave.outward) > .1;
        if (hull) {
            // A low sheet fans away from the sill. Droplets at its leading
            // edge travel higher. Stable seeds keep this continuous in photos.
            V tangent(-wave.outward.z, 0, wave.outward.x);
            int jets = int(24. + wave.strength * 69.);
            unsigned seed = 1973u + unsigned(abs(wave.point.x * 971. + wave.point.z * 1347.));
            auto rnd = [&]() {
                seed = 1664525u * seed + 1013904223u;
                return double(seed >> 8) / 16777216.;
            };
            for (int i = 0; i < jets && activeDust < available; ++i) {
                double lateral = rnd() * 2. - 1., power = rnd(), spread = rnd(), tint = rnd();
                double age = wave.age - .055 * spread;
                double lift = (1.5 + power * 6.7) * sqrt(wave.strength) * (1. - .34 * lateral * lateral);
                double lifetime = min(.75, 2. * lift / 9.81);
                if (age < 0. || age >= lifetime)
                    continue;
                V origin = wave.point + tangent * (lateral * .69) + wave.outward * (.31 * spread);
                V velocity = wave.carry +
                             wave.outward * ((1.1 + 4.1 * spread + 1.1 * power) * sqrt(wave.strength)) +
                             tangent * (lateral * 2.48);
                size_t slot = activeDust++;
                at[slot] = {origin.x, origin.y + .014, origin.z, f.t - age};
                vel[slot] = {velocity.x, lift, velocity.z, .102 + .126 * (1. - power)};
                kind[slot] = {-3., tint, .36 + .4 * wave.strength, lifetime};
                if (i % 4 == 0 && age < .37 && activeDust < available) {
                    size_t mist = activeDust++;
                    at[mist] = at[slot];
                    vel[mist] = {velocity.x * .82, lift * .52, velocity.z * .82, .68 + .45 * spread};
                    kind[mist] = {-1., tint, .139 * wave.strength, .37};
                }
            }
            continue;
        }
        int drops = int(6 + wave.strength * 32.);
        for (int i = 0; i < drops && activeDust < available; ++i) {
            double a = 2.399963 * i, noise = .5 + .5 * sin(73.74 * i + wave.point.x);
            double lift = (2.7 + 3.2 * noise) * sqrt(wave.strength);
            double life = min(.77, 2. * lift / 9.81);
            if (wave.age >= life)
                continue;
            size_t index = activeDust++;
            double speed = 1.35 + wave.strength * 3. * (1. - noise);
            at[index] = {wave.point.x, wave.point.y + .027, wave.point.z, f.t - wave.age};
            vel[index] = {speed * cos(a), lift, speed * sin(a), .049 + .093 * wave.strength};
            kind[index] = {-3., noise, wave.strength, life};
        }
    }
    auto history = trail.rbegin();
    const auto newest = int64_t(floor(f.t * 96.));
    for (int n = 0; n < 64 && activeDust + 1 < available; ++n) {
        const double birth = (newest - n) / 96.;
        double age = f.t - birth;
        while (history != trail.rend() && history->first > birth)
            ++history;
        if (history == trail.rend())
            break;
        auto& v = history->second;
        double speed = hypot(v.v, v.vy);
        unsigned seed = unsigned(newest - n) * 1664525u;
        auto rand = [&]() {
            seed = 1664525u * seed + 1013904223u;
            return double(seed >> 8) / 16777216.;
        };
        for (int i_ = 0; i_ < 24 && activeDust < available; ++i_) {
            const int i = i_ % 4;
            auto& patch = v.patch[i];

            bool puddle = patch.filmDepth > .0006;
            bool surf = patch.water > .01 || puddle;
            if (surf && patch.spray < .002) continue;
            const int packets=surf ? 1+int(5.*sqrt(patch.spray)) : patch.mire < .12 ? 1 : 3;
            if (i_/4 >= packets) continue;
            if (!surf && (v.ride.airborne() || (v.wheelDirt[i] < .17 && patch.carry < .34)))
                continue;
            double shear = smooth(80., 5500., patch.work);
            double energy = clip((smooth(.8, 17., speed) + shear * .64) * clip(v.ride.support[i]));
            if (surf)
                energy = max(energy, patch.spray);
            if (energy < .02 || (!surf && v.stance.on))
                continue;
            double strength = surf ? patch.spray : clip(patch.sink * 23. + .28 * shear);
            double side = i % 2 ? 1. : -1.;
            const bool slop = !surf && patch.mire > .12;
            int type = surf && !slop ? -3 : slop ? -5 : patch.sand > .3 ? -4 : patch.grass > .55 && patch.mud < .25 ? -6 : -5;
            V pos = V(v.frame * glm::dvec4(v.axle(i), v.ride.travel[i] + patch.sink + .067, v.trackOffset(i), 1.));
            if (surf)
                pos.y = puddle ? pos.y : patch.waterY + .030;
            double fan = side * (.5 + rand() * 2.65) * energy;
            if (surf)
                fan *= .48 + 1.15 * strength;
            double back = -v.v * (.05 + rand() * .19) - sign(v.v) * shear * rand() * 3.5;
            double up = (.55 + rand() * (surf ? 4.36 : 2.3)) * energy;
            if (surf) {
                // Outward bow sheet and trailing droplets in the world frame.
                // Entrain some of the car's speed, even when reversing.
                const double depth=smooth(.002,.135,patch.water);
                const double jet=min(23.,max(speed,abs(v.drive[i].speed)*.62)+max(0.,-v.ride.vy));
                const bool bow=depth>.08 && (i_/4)%2==0;
                const double charge=(.32+.68*depth)*sqrt(strength);
                fan=side*(.72+jet*(.19+.34*rand()))*charge;
                back=v.v*(bow?.48+.34*rand():.08+.20*rand());
                up=(.72+jet*(.077+.215*rand()))*charge;
                pos+=V(v.frame[2])*(side*.12)+V(v.frame[0])*((bow?.13:-.13)*sign(v.v));
                energy=sqrt(strength);
            }
            else if (patch.mud > .2)
                up += min(2.3, shear * patch.mud * 3.);
            back -= .10 * (v.drive[i].speed - v.v);
            fan += v.vy * .24;
            double life = min(.66, .064 + 2. * up / 9.81);
            if (age >= life)
                continue;
            double size = (slop ? .006 + .020 * rand() * rand() : .012 + .038 * rand()) * (surf ? 1.24 + strength * 2.04 : 1.) * (type == -4 ? .72 : 1.);
            size_t slot = activeDust++;
            at[slot] = {pos.x, pos.y, pos.z, f.t - age};
            vel[slot] = {cos(v.h) * back - sin(v.h) * fan, up, sin(v.h) * back + cos(v.h) * fan, size};
            kind[slot] = {type, rand(), clip(.22 + strength) * energy, life};
        }
    }
    // Masonry dust shares the live particle stream. Leave all 6144 rain
    // slots available even when several floors come down together.
    for (const int id : traffic.farm.activeImpacts) {
        const auto& hit = traffic.farm.impacts.at(id);
        if (activeDust >= at.size() - 6144)
            break;
        if (!hit.broken() || hit.age > 3.95 || length(hit.base - f.pose.pos) > 100.)
            continue;
        const auto& item = road.world.objects[id];
        if (!item.stone() || item.kind == "finish")
            continue;
        bool floor = item.kind == "upper";
        auto sections = floor ? traffic.farm.collapsing.find(item.building) : traffic.farm.collapsing.end();
        if (floor && sections == traffic.farm.collapsing.end())
            continue;
        int count = floor ? max(85, int(sections->second.size()) * 3) :
                    item.kind == "masonry" ? 11 : item.kind == "pot" ? 2 : 6;
        unsigned seed = (id + 13u) * 10007u;
        auto sample = [&]() {
            seed = 1664525u * seed + 1013904223u;
            return double(seed >> 8) / 16777216.;
        };
        for (int n = 0; n < count && activeDust < at.size() - 6144; ++n) {
            double dx = 2. * sample() - 1., dz = 2. * sample() - 1.;
            const auto* section = floor ? &sections->second[n % sections->second.size()] : nullptr;
            double delay = section ? min(section->impact,section->finish) - .056 + sample() * .12 : sample() * .13;
            double size = (floor ? 1.55 : .57) + sample() * (floor ? .9 : .51);
            double life = (floor ? 1.84 : 1.11) + sample() * .53;
            double height = sample() * (floor ? .78 : .4);
            double spin = sample();
            double age = hit.age - delay;
            if (age < 0 || age >= life)
                continue;
            V plume = hit.base + V(item.cosine * dx * item.half.x + item.sine * dz * item.half.z, height,
                                   item.cosine * dz * item.half.z - item.sine * dx * item.half.x);
            if (section) {
                if (section->side < 4) {
                    bool front = section->side == 0 || section->side == 3;
                    dx *= (front ? section->half : .58) / item.half.x;
                    dz *= (front ? .58 : section->half) / item.half.z;
                }
                plume = section->pivot + section->drift * (section->impact - section->start) +
                        V(item.cosine * dx * item.half.x + item.sine * dz * item.half.z, 0.,
                          item.cosine * dz * item.half.z - item.sine * dx * item.half.x);
                plume.y = section->ground + height;
                if (section->obstructed) {
                    // The joint failed against another wall. Release the
                    // cloud at the joint, even several floors above the street.
                    plume = section->stop + V(dx*.68, height*.68, dz*.68);
                    size *= .62;
                    life *= .82;
                    if (age >= life)
                        continue;
                }
            }
            auto slot = activeDust++;
            at[slot] = {plume.x, plume.y, plume.z, f.t - age};
            vel[slot] = {dx * 2. + f.car.air.wind.x * .2, .66 + height, dz * 2. + f.car.air.wind.z * .2, size};
            kind[slot] = {.25, spin, (floor ? .72 : .47) * (1. - .72 * f.clock.rain), life};
        }
    }
    auto& field=falling[viewer];
    field.step(f.t,f.live ? f.car.air.wind : wind.at(f.pose.pos.x,f.pose.pos.z));
    if (!drops) return;
    // Reproducible positions are independent of the particle budget and
    // do not change when the camera rotates or photo mode stops the clock.
    unsigned seed = 73123;
    auto rnd = [&]() {
        seed = seed * 1664525u + 1013904223u;
        return double(seed >> 8) / 16777216.;
    };
    V motion = f.photo ? V(0) : V(f.car.frame[0]) * f.car.v + V(f.car.frame[2]) * f.car.vy;
    const V relative=motion-V(field.velocity.x,0.,field.velocity.y);
    const int flakes = int(round(drops * snowWeight / (rainWeight+snowWeight)));
    for (int i = 0; i < drops; ++i) {
        size_t slot = activeDust++;
        at[slot] = {rnd(), rnd(), rnd(), rnd()};
        if(i<flakes) {
            vel[slot] = {motion.x, motion.y, motion.z, 0};
            kind[slot] = {5, 1., snowWeight, 1};
        } else {
            vel[slot] = {relative.x,relative.y,relative.z,field.offset.x};
            kind[slot] = {5,0.,rainWeight,field.offset.y};
        }
    }
}
} // namespace coast
