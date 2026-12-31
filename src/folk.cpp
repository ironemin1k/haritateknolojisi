// Townspeople anticipate traffic, choose a clear exit and keep their
// footing when a car cuts across the pavement.
#include "scene.h"
#include "crowd.h"
#include "vehicle_contact.h"
namespace coast {
namespace {
struct Threat {
    V at, fwd, side, vel;
    double nose, tail, width, turn, speed;
};
double along(const Threat& c, V p) { return dot(p - c.at, c.fwd); }
double beside(const Threat& c, V p) { return dot(p - c.at, c.side); }
// Positions are the soles, and the car axes keep the real overhangs in
// reverse. Look ahead along the swept path instead of using the car's speed
// as an axis. A car sliding sideways has its full length across that path.
struct Approach {
    const Threat* car=nullptr;
    double time=10.,nearby=1e9;
    V course{0.},normal{0.};
    double half=0.,offset=0.;
};

using Walker=Scene::Person;
double distanceXZ(V a,V b) {return hypot(a.x-b.x,a.z-b.z);}
double bodyGap(const Threat& car,V point) {
    const double u=along(car,point);
    return max({u-car.nose,-car.tail-u,abs(beside(car,point))-car.width});
}
double crossExtent(const Threat& c,V axis) {
    const double facing=dot(c.fwd,axis);
    return abs(dot(c.side,axis))*c.width+max(c.nose*facing,-c.tail*facing);
}

Approach danger(const vector<Threat>& cars,const Walker& p) {
    Approach best;
    for (const auto& c:cars) {
        if (abs(p.at.y-c.at.y)>2.4) continue;
        const double dist=distanceXZ(p.at,c.at);
        best.nearby=min(best.nearby,dist);
        if (c.speed<.18 || dist>5.+c.speed*2.4) continue;
        V point=c.at,w=c.vel/c.speed;
        const double margin=.66+.26*p.nerve;
        const double interval=.10;
        const double turn=clip(c.turn,-2.4,2.4)*interval;
        const double cs=cos(turn),sn=sin(turn);
        const V across(-w.z,0.,w.x);
        const double nose=crossExtent(c,w), tail=crossExtent(c,-w);
        const double half=max(crossExtent(c,across),crossExtent(c,-across));
        for (double t=0.;t<min(2.25,best.time);t+=interval) {
            const V n(-w.z,0.,w.x),d=p.at-point;
            const double a=dot(d,w),b=dot(d,n);
            if (a< -tail-.25) break; // clear of the trailing bumper
            if (a<nose+c.speed*interval+.46 && abs(b)<half+margin) {
                const double seconds=t+max(0.,(a-nose-.46)/c.speed);
                if (seconds<best.time && seconds<1.45+.54*p.nerve) {
                    best.car=&c,best.time=seconds,best.course=w,best.normal=n,best.half=half,best.offset=b;
                }
                break;
            }
            point+=w*(c.speed*interval);
            w=V(w.x*cs-w.z*sn,0.,w.x*sn+w.z*cs);
        }
    }
    return best;
}

bool openFeet(const Scene& scene,const Traffic& traffic,V start,V end) {
    const int steps=max(1,int(ceil(distanceXZ(start,end)/.32)));
    for (int k=1;k<=steps;++k) {
        V at=glm::mix(start,end,k/double(steps));
        const double y=scene.road.level(at.x,at.z,at.y);
        if (abs(y-at.y)>.38 || !scene.footRoom(V(at.x,y,at.z),&traffic.farm)) return false;
    }
    return true;
}

bool chooseExit(const Scene& scene,const Traffic& traffic,const vector<Threat>& cars,Walker& p,const Approach& danger) {
    const auto& threat=*danger.car;
    const V n=danger.normal,w=danger.course;
    const double b=danger.offset;
    double price=1e9;
    V target=p.at;
    bool wall=false;
    vector<const Walker*> neighbours;
    for (const auto& other:scene.people)
        if (&p!=&other && abs(other.at.y-p.at.y)<2. && abs(other.at.x-p.at.x)<6. && abs(other.at.z-p.at.z)<6.)
            neighbours.push_back(&other);
    auto consider=[&](V to,bool shelter) {
        to.y=scene.road.level(to.x,to.z,p.at.y);
        const V diff=to-p.at;
        const double distance=distanceXZ(to,p.at);
        if (distance<.03 || abs(diff.y)>.56 || distance>price+.6) return;
        if (!openFeet(scene,traffic,p.at,to)) return;
        double cost=distance+.21*abs(dot(diff,w))-(shelter?.28:0.);
        for (const auto* other:neighbours) {
            const V next=other->doing==Walker::Run || other->doing==Walker::Sidestep?other->to:other->at;
            const V flat(diff.x,0.,diff.z);
            const double part=clip(dot(other->at-p.at,flat)/dot(flat,flat));
            if (distanceXZ(next,to)<.83 || distanceXZ(other->at,p.at+flat*part)<.58) cost+=8.;
        }
        for (const auto& c:cars) {
            if (&c==&threat || abs(to.y-c.at.y)>2.4) continue;
            if (bodyGap(c,to)<.56) return;
            if (c.speed<.15) {
                if (bodyGap(c,(p.at+to)*.5)<.4) return;
            } else {
                const double arrival=clip(dot(to-c.at,c.vel)/dot(c.vel,c.vel),0.,1.6);
                if (bodyGap(c,to-arrival*c.vel)<.75) cost+=12.;
            }
        }
        const auto r=scene.road.nearest(to.x,to.z,to.y);
        cost+=1.2*smooth(.5,-.4,r.d-scene.road.at(r.s).hw);
        if (cost<price) price=cost,target=to,wall=shelter;
    };
    const double preferred=b>=0.?1.:-1.;
    for (double side:{preferred,-preferred}) for (double forward:{0.,.92,-.92,1.85,-1.85})
        consider(p.at+n*(side*(danger.half+1.12)-b)+w*forward,false);
    V foot,out;
    if (scene.wallBehind(p.at,2.5,foot,out)) {
        foot+=out*.12;
        if (abs(b+dot(foot-p.at,n))>danger.half+.58) consider(foot,true);
    }
    if (price>=1e8) return false;
    const double needed=distanceXZ(p.at,target)/max(.18,danger.time-.12);
    const bool urgent=needed>3.45;
    if (urgent && p.doing==Walker::Calm)
        const_cast<Traffic&>(traffic).lom.noises.push_back({p.at,100,900.,true});
    p.doing=urgent?Walker::Sidestep:Walker::Run;
    p.since=0.,p.clearTime=0.,p.to=target,p.wall=wall;
    if (wall) p.wallFace=atan2(-out.z,out.x);
    p.hurry=clip(needed*1.18,2.1,6.45);
    return true;
}

// A cut can put the player one frame away from a pedestrian who was
// previously out of view. Start the first pose part-way along the checked
// exit, keeping as much of the stride as the remaining time permits.
void enterView(const Scene& scene,const Traffic& traffic,const vector<Threat>& cars,
               Walker& p,const Approach& a) {
    const double left=distanceXZ(p.at,p.to);
    if (left<.03 || a.time>.55) return;
    const V dir=V(p.to.x-p.at.x,0.,p.to.z-p.at.z)/left;
    const double side=dot(dir,a.normal);
    if (abs(side)<.05) return;
    const double clear=(a.half+.56-copysign(1.,side)*a.offset)/abs(side);
    // A sidestep slows as the walker reaches the end of the exit.
    const double pace=min(p.hurry,sqrt(25.*max(.01,left-clear)));
    const double advance=min(left,clear-pace*max(0.,a.time-.035));
    if (advance<=0.) return;
    V at=p.at+dir*advance;
    at.y=scene.road.level(at.x,at.z,p.at.y);
    if (!openFeet(scene,traffic,p.at,at)) return;
    for (const auto& c:cars)
        if (&c!=a.car && abs(c.at.y-at.y)<2.4 && bodyGap(c,at)<.5) return;
    for (const auto& other:scene.people)
        if (&p!=&other && abs(other.at.y-at.y)<2. && distanceXZ(at,other.at)<.58) return;
    p.at=at;
    p.guard=clip(advance/left);
}

// Last resort when a car appears too close for a stride. Stay at ground
// level and try all four exits, rejecting walls and neighbouring vehicles.
void separateWalker(const Scene& scene,const Traffic& traffic,const vector<Threat>& cars,Walker& p) {
    for (const auto& c:cars) {
        if (abs(p.at.x-c.at.x)+abs(p.at.z-c.at.z)>9. || abs(p.at.y-c.at.y)>2.4 || bodyGap(c,p.at)>=.5) continue;
        const double a=along(c,p.at),b=beside(c,p.at);
        V best=p.at;
        double score=1e9;
        auto check=[&](V delta) {
            V at=p.at+delta;
            at.y=scene.road.level(at.x,at.z,p.at.y);
            if (abs(at.y-p.at.y)>.6 || !openFeet(scene,traffic,p.at,at)) return;
            double cost=length(delta);
            if (c.speed>.2 && dot(delta,c.vel)>.05) cost+=6.;
            for (const auto& other:cars) {
                if (abs(at.y-other.at.y)>2.4) continue;
                if (bodyGap(other,at)<.49) return;
            }
            for (const auto& other:scene.people)
                if (&other!=&p && abs(other.at.y-at.y)<2. && distanceXZ(at,other.at)<.6) cost+=5.;
            if (cost<score) score=cost,best=at;
        };
        for (double sign:{1.,-1.}) {
            check(c.side*(sign*(c.width+.53)-b));
            check(c.fwd*((sign>0.?c.nose+.53:-c.tail-.53)-a));
        }
        if (score>4.) for (double sx:{-1.,1.}) for (double sz:{-1.,1.})
            check(c.side*(sz*(c.width+.56)-b)+c.fwd*((sx>0.?c.nose+.56:-c.tail-.56)-a));
        if (score>=1e8) continue;
        p.at=best;
        if (p.doing!=Walker::Sidestep && p.doing!=Walker::Run) {
            p.doing=Walker::Brace,p.since=0.,p.to=p.at,p.wall=false,p.vel=V(0.);
        }
        p.clearTime=0.;
    }
}
} // namespace
bool Scene::wallBehind(V at, double reach, V& spot, V& out) const {
    const auto& wild = road.world.wild;
    if (!wild.ground) return false;
    const int i0 = int(floor((at.x - wild.ground.x0) / WildSurvey::cell)), j0 = int(floor((at.z - wild.ground.z0) / WildSurvey::cell));
    double best = reach;
    for (int j = j0 - 1; j <= j0 + 1; ++j) for (int i = i0 - 1; i <= i0 + 1; ++i) {
        const auto it = road.world.blocks.find(i + 4096 * j);
        if (it == road.world.blocks.end()) continue;
        for (int k : it->second) {
            const auto& b = wild.boxes[k];
            if (b.hy < 2. || wild.weakness(k)) continue;
            const V x(cos(b.yaw), 0., -sin(b.yaw)), z(sin(b.yaw), 0., cos(b.yaw)), d(at.x - b.x, 0., at.z - b.z);
            const double u = dot(d, x), v = dot(d, z), ox = abs(u) - b.hx, oz = abs(v) - b.hz;
            if (max(ox, oz) > best || (ox > 0. && oz > 0.)) continue;
            if (max(ox, oz) < -.6) continue;
            best = max(ox, oz);
            if (ox > oz) out = x * sign(u), spot = V(b.x, 0., b.z) + out * (b.hx + .24) + z * clip(v, -b.hz + .5, b.hz - .5);
            else out = z * sign(v), spot = V(b.x, 0., b.z) + out * (b.hz + .24) + x * clip(u, -b.hx + .5, b.hx - .5);
        }
    }
    if (best >= reach) return false;
    spot.y = road.level(spot.x, spot.z, at.y);
    return abs(spot.y - at.y) < .7;
}
double Scene::nearestTo(const Car& c, int* doing, string* tale) const {
    double best = 1e9;
    const V fwd(cos(c.h), 0., sin(c.h)), side(-sin(c.h), 0., cos(c.h));
    for (const auto& p : people) {
        const V d = p.at - c.pos;
        if (abs(d.x) + abs(d.z) > 30. || abs(d.y) > 2. || p.lift > 1.1) continue;
        const double a = dot(d, fwd), b = dot(d, side), ox = max(a - c.nose(), -c.tail() - a), oz = abs(b) - c.width();
        const double gap = max(ox, oz) < 0. ? max(ox, oz) : hypot(max(0., ox), max(0., oz));
        if (gap < best) { best = gap; if (doing) *doing = p.doing; if (tale) { char b_[160]; snprintf(b_, sizeof b_, "doing %d since %.2f lift %.2f ahead %.2f beside %.2f car %.1f m/s y %.2f vel %.1f %.1f", int(p.doing), p.since, p.lift, a, b, c.v, d.y, dot(p.vel, fwd), dot(p.vel, side)); *tale = b_; } }
    }
    return best;
}
void Scene::crews() {
    const auto& all = road.world.wild.errands;
    takenErrands.assign(all.size(), 0);
    for (int k = 0; k < int(all.size()); ++k) {
        const auto& e = all[k];
        const auto n = road.nearest(e.x, e.z, e.y);
        const auto q = road.at(n.s);
        if (n.d > q.hw + 34. || road.gravel(n.s) || road.highway(n.s) || abs(q.y - e.y) > 6.) continue;
        const double u = -(e.x - q.x) * q.hz + (e.z - q.z) * q.hx;
        calls[road.indexOf(n.s)].push_back({k, n.s, u}), doorstep[k] = {road.indexOf(n.s), n.s};
    }
    for (auto& [way, list] : calls) sort(list.begin(), list.end(), [](auto& a, auto& b) { return a.s < b.s; });
}
// Another place on the same road, and the way there: out to the pavement, along it, over the street where nobody comes, and in again.
bool Scene::plan(Person& p, unsigned& seed) {
    const auto& all = road.world.wild.errands;
    const auto random = [&] { return (seed = seed * 1664525u + 1013904223u) / 4294967296.; };
    const auto it = doorstep.find(p.errand);
    if (it == doorstep.end()) return false;
    const auto& list = calls[it->second.first];
    const double from = it->second.second;
    const auto walk = [&](double s, double side) { const auto q = road.at(s); const double u = side * (q.hw + .95); const V v(q.x - q.hz * u, 0., q.z + q.hx * u); return V(v.x, road.world.height(v.x, v.z), v.z); };
    const auto side_ = [&](int k) { const auto& e = all[k]; const auto n = doorstep[k]; const auto q = road.at(n.second); return -(e.x - q.x) * q.hz + (e.z - q.z) * q.hx >= 0. ? 1. : -1.; };
    for (int tries = 0; tries < 7; ++tries) {
        const auto& c = list[size_t(random() * list.size()) % list.size()];
        const double far_ = abs(c.s - from);
        const auto& e = all[c.errand];
        if (c.errand == p.errand || takenErrands[c.errand] || far_ < 5. || far_ > 130. || e.kind == 7.f || e.kind == 5.f) continue;
        const double a = side_(p.errand), b = side_(c.errand), dir = c.s > from ? 1. : -1.;
        vector<V> way{p.at, walk(from, a)};
        const double over = a == b ? 1e9 : from + (c.s - from) * (.25 + .5 * random());
        for (double s = from + dir * 3.; (c.s - s) * dir > 1.5; s += dir * 3.) {
            if ((over - s) * dir < 0. && (over - s) * dir >= -3.) way.push_back(walk(s, a));
            way.push_back(walk(s, (s - over) * dir >= 0. ? b : a));
        }
        way.push_back(walk(c.s, b)), way.push_back(V(e.x, e.y, e.z));
        // Every step of it has to be ground for feet.
        bool good = true;
        for (size_t k = 1; k + 1 < way.size() && good; ++k) {
            const auto near_ = road.nearest(way[k].x, way[k].z, way[k].y);
            const bool crossing = length(way[k] - way[k - 1]) > 4.5;
            good &= abs(way[k].y - way[k - 1].y) < .55 + .30 * length(way[k] - way[k - 1]) && (footRoom(way[k]) || k == 1) && near_.d > road.at(near_.s).hw + .25 && !road.stretch(near_.s);
            if (!good && crossing) break;
        }
        if (!good) continue;
        if (p.errand >= 0) takenErrands[p.errand] = 0;
        takenErrands[c.errand] = 1;
        p.next = c.errand, p.path = move(way), p.way = 0., p.b = 0., p.stuck = 0.;
        for (size_t k = 1; k < p.path.size(); ++k) p.b += length(V(p.path[k].x - p.path[k - 1].x, 0., p.path[k].z - p.path[k - 1].z));
        return true;
    }
    return false;
}
void Scene::settle() {
    crews();
    unsigned seed = 20261;
    auto random = [&] { return (seed = seed * 1664525u + 1013904223u) / 4294967296.; };
    const auto& all = road.world.wild.errands;
    int sitting = 0, working = 0;
    // About one in three of all the places has somebody at it to begin with; the rest is for them to go to.
    for (const auto& [way, list] : calls)
        for (const auto& c : list) {
            const auto& e = all[c.errand];
            const int kind = int(e.kind);
            const double share = kind == 5 ? .9 : kind == 7 ? .55 : kind == 2 ? .42 : kind == 3 ? .30 : kind == 6 ? .5 : kind == 8 ? .8 : kind == 4 ? .6 : kind == 1 ? .28 : .20;
            if (random() > share || people.size() >= 1700) continue;
            Person p{};
            p.errand = c.errand, takenErrands[c.errand] = 1;
            p.spot = p.here = p.at = V(e.x, e.y, e.z), p.face = p.head = e.face;
            p.phase = random() * 6.283, p.reach = 9. + 8. * random(), p.arm = random() < .3 ? random() * 2. : 0., p.nerve = .75 + .55 * random(), p.temper = random();
            p.speed = .95 + .55 * random(), p.busy = 60. * random(), p.leans = kind == 8;
            sitting += kind == 2 || kind == 3, working += kind == 5;
            crowd->join(Crowd::Townsfolk, p.phase, .94 + .12 * random(), p.here);
            people.push_back(move(p));
        }
    cerr << "People " << people.size() << ", sitting " << sitting << ", at work " << working << ", places " << all.size() << endl;
}
void Scene::life(const Frame& f, const Traffic& traffic) {
    crowd->turnTo(sky.lent);
    const double dt = f.live && !f.photo ? clip(f.dt, 0., .1) : 0.;
    const bool first = !sky.lent; // two views, one crowd
    // ---- every car that could hurt somebody
    vector<Threat> cars;
    const auto threat = [&](V at, double h, double v, double vy, double r, double nose, double tail, double width) {
        const V fwd(cos(h), 0., sin(h)), side(-sin(h), 0., cos(h));
        cars.push_back({V(at.x, at.y, at.z), fwd, side, fwd * v + side * vy, nose, tail, width, r, hypot(v, vy)});
    };
    if (f.live) {
        const auto& c = f.car;
        threat(c.pos, c.h, c.v, c.vy, c.r, c.nose(), c.tail(), c.width());
        for (const auto& o : traffic.cars) {
            if (!o.visible || length(V(o.m[3]) - f.pose.pos) > 160.) continue;
            if (contact::tilted(o)) {
                const auto hull=contact::box(o);
                V forward(hull.axis[0].x,0.,hull.axis[0].z);
                if (dot(forward,forward)<.01) forward=V(hull.axis[2].z,0.,-hull.axis[2].x);
                forward=normalize(forward);
                const V side(-forward.z,0.,forward.x);
                const double half=hull.extent(forward);
                const V floor=hull.centre-V(0.,hull.extent(V(0.,1.,0.)),0.);
                threat(floor,atan2(forward.z,forward.x),dot(o.velocity,forward),dot(o.velocity,side),
                       o.spin-(o.loose?o.loose->spin.y:0.),half,half,hull.extent(side));
                continue;
            }
            const V x = normalize(V(o.m[0]));
            const bool cruising=!o.loose && !o.racer && !o.parked;
            const double speed=cruising?(o.lane.detour.backing?-abs(o.speed):abs(o.speed)):dot(o.velocity,x);
            threat(V(o.m[3]), atan2(x.z, x.x), speed, dot(o.velocity,V(-x.z,0.,x.x)),o.spin,o.frontExtent(),o.rearExtent(),o.width);
        }
    }
    for (size_t i = 0; i < people.size(); ++i) {
        auto& p = people[i];
        auto& act = crowd->acts[i];
        const double off = length(V(p.at.x - f.pose.pos.x, 0., p.at.z - f.pose.pos.z));
        if (first && (dt > 0. || f.cut)) {
            if (f.cut && off > 60.) p.doing=Person::Calm,p.since=9.,p.guard=p.lift=0.,p.vel=V(0.);
            p.since += dt;
            // Where the day would have them.
            V home = p.spot;
            double face = p.face, pace = 0.;
            const auto& errands = road.world.wild.errands;
            const int doing_ = p.errand >= 0 && p.path.empty() ? int(errands[p.errand].kind) : -1;
            if (off > 330. && !f.cut) { act.away = true; continue; }
            if (!p.path.empty()) {
                const auto point = [&](double way) {
                    for (size_t k = 1; k < p.path.size(); ++k) {
                        const double l = hypot(p.path[k].x - p.path[k - 1].x, p.path[k].z - p.path[k - 1].z);
                        if (way <= l || k + 1 == p.path.size()) return glm::mix(p.path[k - 1], p.path[k], l > 1e-6 ? clip(way / l) : 1.);
                        way -= l;
                    }
                    return p.path.back();
                };
                if (p.doing == Person::Calm && length(V(p.at.x, 0., p.at.z) - V(point(p.way).x, 0., point(p.way).z)) < .8) {
                    // Before the kerb they look, and wait until nothing comes.
                    const V ahead_ = point(p.way + 1.1);
                    const auto here_ = road.nearest(ahead_.x, ahead_.z, ahead_.y);
                    const auto now_ = road.nearest(p.at.x, p.at.z, p.at.y);
                    bool wait = false;
                    if (here_.d < road.at(here_.s).hw + .1 && now_.d > road.at(now_.s).hw + .1)
                        for (const auto& c : cars) {
                            const V d = V(ahead_.x - c.at.x, 0., ahead_.z - c.at.z);
                            wait |= c.speed > 1.5 && length(d) < 9. + c.speed * 4.5 && dot(d, c.vel) > 0.;
                        }
                    if (!wait) p.way += p.speed * dt, pace = p.speed;
                    if (p.way >= p.b) {
                        p.errand = p.next, p.path.clear(), p.way = 0.;
                        const auto& e = errands[p.errand];
                        const int kind = int(e.kind);
                        p.spot = V(e.x, e.y, e.z), p.face = e.face, p.leans = kind == 8;
                        p.busy = kind == 0 ? 12. + 50. * p.temper : kind == 1 ? 5. + 11. * p.temper : kind == 2 ? 50. + 130. * p.temper : kind == 3 ? 40. + 90. * p.temper : 14. + 40. * p.temper;
                    }
                }
                if (!p.path.empty()) {
                    home = point(p.way);
                    const V d = point(p.way + .5) - home;
                    if (length(V(d.x, 0., d.z)) > .05) face = atan2(-d.z, d.x);
                } else home = p.spot, face = p.face;
            } else {
                if (doing_ == 6 || doing_ == 7) face += sin(f.t * .13 + p.phase) * .35;
                if (p.doing == Person::Calm && doing_ != 5 && doing_ != 7 && (p.busy -= dt) < 0.) {
                    static unsigned lot = 991;
                    if (!plan(p, lot)) p.busy = 6. + 12. * p.temper;
                }
            }
            const bool entering=f.cut || act.away;
            // Gone in through the door.
            act.away = doing_ == 0 && p.path.empty() && p.doing == Person::Calm && length(V(p.at.x - p.spot.x, 0., p.at.z - p.spot.z)) < .5;
            const auto approach=danger(cars,p);
            const auto* worst=approach.car;
            const double closest=approach.nearby;
            if (worst) {
                p.clearTime=0.;
                const bool going=p.doing==Person::Run || p.doing==Person::Sidestep;
                const double onPath=abs(approach.offset+dot(p.to-p.at,approach.normal))-approach.half;
                if ((!going && (p.doing!=Person::Brace || p.since>.2)) || (going && onPath<.56)) {
                    if (!chooseExit(*this,traffic,cars,p,approach)) {
                        p.doing=Person::Brace,p.to=p.at,p.wall=false,p.since=0.;
                    } else if (entering && !going && !act.away) enterView(*this,traffic,cars,p,approach);
                }
            } else p.clearTime+=dt;
            const auto go = [&](V to, double speed) {
                V d(to.x - p.at.x, 0., to.z - p.at.z);
                const double l = length(d);
                p.vel = l > .02 ? d / l * min(speed, l / max(dt, 1e-3)) : V(0.);
                p.at.x += p.vel.x * dt, p.at.z += p.vel.z * dt;
                return l < .06;
            };
            switch (p.doing) {
            case Person::Sidestep:
            case Person::Run: {
                const double left=distanceXZ(p.to,p.at);
                double speed=p.hurry;
                if (worst) speed=max(speed,min(6.45,left/max(.1,approach.time-.06)));
                const double stop=sqrt(25.*left);
                const bool moving=!go(p.to,min(stop,speed));
                if (moving && length(p.vel)>.1) p.head=atan2(-p.vel.z,p.vel.x);
                if (!moving || p.since>2.6) {
                    p.doing=Person::Brace,p.since=0.,p.vel=V(0.);
                    if (p.wall) p.head=p.wallFace;
                }
                break;
            }
            case Person::Brace:
                p.vel=V(0.);
                if (worst && !p.wall) p.head=atan2(p.at.z-worst->at.z,worst->at.x-p.at.x);
                if (p.clearTime>.32 && p.since>.24) p.doing=Person::Recover,p.since=0.;
                break;
            case Person::Recover:
                p.vel=V(0.);
                if (p.since>.38) p.doing=Person::Cross,p.since=0.;
                break;
            case Person::Cross:
                // They look after it and say what they think of it.
                p.vel = V(0.);
                p.head += angle(atan2(p.at.z - f.car.pos.z, f.car.pos.x - p.at.x) - p.head) * min(1., dt * 6.);
                if (p.since > 1.4 + 1.6 * p.temper) p.doing = Person::Calm, p.since = 0., p.wall = false;
                break;
            default: {
                const double gap = length(V(home.x - p.at.x, 0., home.z - p.at.z));
                bool blocked = false;
                // A car that stands in the way is walked round, or waited for.
                for (const auto& c : cars) {
                    const V next = home;
                    if (abs(along(c, next) - .5 * (c.nose - c.tail)) < .5 * (c.nose + c.tail) + .5 && abs(beside(c, next)) < c.width + .5 && abs(next.y - c.at.y) < 2.) blocked = true;
                }
                if (blocked) {
                    p.vel = V(0.);
                    if (!p.path.empty() && (p.stuck += dt) > 5.) p.way = min(p.b, p.way + 1.2), p.stuck = 0.; // round it
                } else if (gap > .5) go(home, 1.5), p.head += angle(atan2(-p.vel.z, p.vel.x) - p.head) * min(1., dt * 7.);
                else {
                    const V was = p.at;
                    p.at.x += (home.x - p.at.x) * min(1., dt * 9.), p.at.z += (home.z - p.at.z) * min(1., dt * 9.);
                    p.vel = dt > 0. ? (p.at - was) / dt : V(0.);
                    const double awe = p.leans ? 0. : 1. - smooth(p.reach * .75, p.reach, closest);
                    if (!pace) face += angle(atan2(p.at.z - f.car.pos.z, f.car.pos.x - p.at.x) - face) * smooth(.1, .9, awe) * .8;
                    p.head += angle(face - p.head) * min(1., dt * 4.);
                }
            }
            }
            if (closest<8.) separateWalker(*this,traffic,cars,p);
            const bool afraid=p.doing==Person::Sidestep || p.doing==Person::Brace;
            p.guard+=((afraid?1.:0.)-p.guard)*(1.-exp(-(afraid?15.:6.)*dt));
            p.lift=p.doing==Person::Sidestep?.082*sin(pi*clip((p.since-.035)/.265)):0.;
            p.at.y = road.level(p.at.x, p.at.z, p.at.y + .3);
            p.here = p.at;
        }
        act.at = p.at + V(0., p.lift, 0.);
        act.lying = false;
        act.head = p.head;
        const auto& c = f.car;
        const double awe = 1. - smooth(p.reach * .75, p.reach, length(V(c.pos.x - p.at.x, 0., c.pos.z - p.at.z)));
        act.gaze = atan2(p.at.z - c.pos.z, c.pos.x - p.at.x);
        act.startled = p.doing==Person::Run || p.doing==Person::Sidestep || p.doing==Person::Brace;
        act.notice = p.doing == Person::Calm ? smooth(.1, .7, awe) : 1.;
        act.greet = p.doing != Person::Calm || !p.path.empty() || p.leans || p.arm <= 0. ? 0. : smooth(.55, 1., awe) * smooth(9., 4., hypot(c.v, c.vy));
        act.pace = p.path.empty() || p.doing != Person::Calm ? 0. : p.speed;
        const int at_ = p.errand >= 0 && p.path.empty() && p.doing == Person::Calm && length(p.vel) < .3 ? int(road.world.wild.errands[p.errand].kind) : -1;
        const double ease_ = dt > 0. ? min(1., dt * 3.) : f.cut ? 1. : 0.;
        act.sit += ((at_ == 2 || at_ == 3 ? 1. : 0.) - act.sit) * ease_, act.mend += ((at_ == 5 ? 1. : 0.) - act.mend) * ease_;
        act.guard=p.guard;
        act.wall = p.wall && p.doing==Person::Brace ? p.guard : 0.;
        act.lean = p.leans && p.doing == Person::Calm && length(p.vel) < .2 ? 1. : 0.;
        act.cross = p.doing == Person::Cross ? smooth(0., .25, p.since) * smooth(1.4 + 1.6 * p.temper, 1. + 1.6 * p.temper, p.since) : 0.;
        act.temper = p.temper;
    }
    const double hour = f.clock.hour;
    crowd->weather(f.live ? f.clock.rain : 0., f.live ? (hour > 12. ? smooth(19.6, 22.4, hour) : smooth(7., 5., hour)) : 0.);
    crowd->step(f.t, dt, f.cut);
}
} // namespace coast
