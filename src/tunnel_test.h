#pragma once
// Sample all road heights from the perspective of the chassis, including
// the outboard hull probe while a car is scraping the wall.
static void checkTunnels(const Road& road) {
    // Exercise the same tyre lookup on two vertically stacked surfaces.
    auto sample=make_unique<Road::Landscape>();
    sample->pebbles[0].push_back({0,V(4.,460.,6.),V(.25,.12,.28),0.,nullptr});
    require(sample->pebble(4.,6.,277.)==277. && sample->pebble(4.,6.,460.)>460.1,
            "Rock and tunnel floor must not share a contact");
    size_t portals=0, samples=0, exposed=0, escapes=0, jumps=0, pavement=0;
    double highest=0., maxJoin=0., worstS=0., lateral=0.;
    for (const auto& way:road.ways) for (const auto& tube:way.spans) {
        if (!tube.tunnel) continue;
        Car car{};
        car.ride.active=true;
        for (double s=tube.from+2.;s<tube.to-2.;s+=.75) {
            const auto p=road.at(s);
            auto height=[&](double u) {
                return road.contactHeight(p.x-p.hz*u,p.z+p.hx*u,car);
            };
            for (double side:{-1.,1.}) {
                car.s=s; car.u=side*(p.hw+.10);
                car.x=p.x-p.hz*car.u; car.z=p.z+p.hx*car.u;
                car.ride.y=p.y-car.u*p.bank+.05;
                for (double shoulder:{-.25,.28,.82,1.02,1.12,1.32}) {
                    ++samples;
                    const double u=(p.hw+shoulder)*side;
                    const double delta=height(u)-(p.y+road.surface(s,u,p.bank));
                    if (shoulder<0. && abs(delta)>.08) ++pavement;
                    if (delta>.45 || delta<-.35) {
                        ++escapes;
                        if (shoulder<=1.05) ++exposed;
                        if (abs(delta)>highest) highest=abs(delta),worstS=s,lateral=u;
                    }
                }
            }
        }
        for (double s:{tube.from,tube.to}) {
            ++portals;
            const auto p=road.at(s);
            for (int j=-19;j<=19;++j) {
                car.s=s; car.u=p.hw*j/20.;
                car.x=p.x-p.hz*car.u; car.z=p.z+p.hx*car.u;
                car.ride.y=p.y-car.u*p.bank;
                auto level=[&](double d) {
                    return road.contactHeight(car.x+p.hx*d,car.z+p.hz*d,car)-p.grade*d;
                };
                const double gap=abs(level(.03)-level(-.03));
                maxJoin=max(maxJoin,gap);
                if (gap>.035) ++jumps;
            }
        }
    }
    cerr<<"Tunnel portals "<<portals<<" probes "<<portals*39<<" gaps over 35 mm "<<jumps<<" peak mm "<<1000.*maxJoin<<endl;
    cerr<<"Tunnel floor and verge probes "<<samples<<" pavement errors "<<pavement<<" inside wall errors "<<exposed
        <<" total errors including hull "<<escapes<<" largest "<<highest<<" m on "<<road.way(worstS).name<<" s "<<worstS-road.way(worstS).base<<" u "<<lateral<<endl;
    require(portals && !jumps && !pavement && !escapes,"Tunnel contact discontinuity");
    cerr<<"Tunnel contact passed"<<endl;
}

// Impact the wall under deep cover. No speed or vertical position is
// overwritten after placement. Test a short hatch and a long pickup.
static void driveTunnelWalls(Player& p) {
    const auto& road=p.road;
    p.trip.saveFile="tests/tunnel-impact.json";
    p.action(Take);
    p.trip.prefs.muted=true;
    p.traffic.quiet=true;
    for (auto& o:p.traffic.cars) o.visible=false;
    Foundry foundry("data/valtorre.vkit",2);
    for (int model:{6,8}) foundry.order(model,{model,{},false},false);
    foundry.wait();
    auto& d=p.driver;
    uint32_t model;
    int drives=0, touches=0, failures=0;
    for (shared_ptr<Casting> shape; foundry.take(model,shape);) {
        require(shape!=nullptr,"Impact test vehicle missing");
        p.mount(factory(model),*shape);
        struct Impact { const char* route; double metres; };
        for (auto [route,metres] : {Impact{"most",1522.}, Impact{"a1a",1580.}, Impact{"karlobag",3960.},
                                   Impact{"a1b",9660.}, Impact{"a1b",10110.}}) {
            const double station=road.on(route,metres);
            const auto start=road.at(station);
            require(road.bored(station),"Impact test must start in a tunnel");
            for (int dir:{1,-1}) for (double side:{1.,-1.}) {
                d.repair();
                d.place(station,side*(start.hw-1.45),19.,dir);
                d.q.h+=side*dir*.255;
                d.was=d.q;
                const auto token=d.q.placement;
                double worst=0., lateral=-100., peak=0., jump=0., prev=start.y;
                bool lost=false;
                for (int frame=0;frame<100;++frame) {
                    d.update(1./60.,{});
                    const auto& c=d.q;
                    const auto at=road.at(c.s);
                    const double height=c.ride.active?c.ride.y:c.pos.y;
                    worst=max(worst,abs(height-at.y));
                    peak=max(peak,d.hit);
                    lateral=max(lateral,side*c.u-at.hw);
                    jump=max(jump,abs(height-prev));
                    prev=height;
                    if (!d.sane() || token!=c.placement || !road.bored(c.s) || &road.way(c.s)!=&road.way(station) ||
                        jump>.65 || worst>1.8 || lateral>1.1) {lost=true;break;}
                }
                ++drives;
                touches+=peak>.01;
                failures+=lost;
                cerr<<"Wall "<<route<<" car "<<model<<" dir "<<dir<<" side "<<side
                    <<" peak hit "<<peak<<" max vertical step "<<jump<<" m, centre past edge "<<lateral<<" m"
                    <<(lost?"  <<<":"")<<endl;
            }
        }
    }
    cerr<<"Tunnel impact drives "<<drives<<" with hits "<<touches<<" escaped or displaced "<<failures<<endl;
    require(drives==40 && touches>=30 && failures==0,"Tunnel impact regression");
}

// Run through the player recovery entry point. A patch of level forest on
// the roof is never a valid replacement for the lane occupied below it.
static void checkBoreRecovery(Player& p) {
    p.trip.saveFile="tests/bore-recovery.json";
    p.action(Take);
    p.trip.prefs.muted=true;
    p.traffic.quiet=true;
    for (auto& o:p.traffic.cars) o.visible=false;
    const auto& road=p.road;
    auto& d=p.driver;
    int cases=0, lost=0, drifts=0, wrong=0;
    double peak=0., jump=0.;
    for (const auto& way:road.ways) for (const auto& tube:way.spans) {
        if (!tube.tunnel) continue;
        const double length=tube.to-tube.from;
        int bad=0;
        double top=0.,first=0.;
        for (double step:{3.,length*.25,length*.5,length*.75,length-3.})
        for (int dir:{1,-1}) for (bool forced:{false,true}) {
            const double s=tube.from+step;
            const auto at=road.at(s);
            d.place(s,dir*road.travelLane(s),0.,dir);
            d.update(1./60.,{});
            const auto stamp=p.trip.revision;
            const double height=d.q.ride.y;
            p.recover(forced);
            for (int i=0;i<12;++i) d.update(1./60.,{});
            const auto& car=d.q;
            const double dy=abs(car.ride.y-height), shift=abs(car.s-s);
            const bool moved=shift>13. || !road.bored(car.s);
            const bool flipped=dir*(cos(car.h)*at.hx+sin(car.h)*at.hz)<.75;
            drifts+=moved;
            wrong+=flipped;
            ++cases;
            if (dy>1.5 || !d.sane() || stamp==p.trip.revision || moved || flipped ||
                road.below(car) || abs(car.u)>road.at(car.s).hw) {
                if (!bad++) first=s-way.base;
                ++lost;
            }
            peak=max(peak,dy);
            top=max(top,dy);
            jump=max(jump,shift);
        }
        if (bad) cerr<<"  "<<way.name<<" first s "<<first<<" length "<<length<<" failures "<<bad<<" max vertical "<<top<<endl;
    }
    cerr<<"Bore recoveries "<<cases<<" failures "<<lost<<" outside/remote "<<drifts<<" wrong direction "<<wrong
        <<" peak vertical "<<peak<<" m along "<<jump<<" m"<<endl;
    require(cases && !lost,"Recovery left the tunnel");
    // The same choice of layer applies to bridge decks above water and
    // low roads. Start from rest and force the ordinary stuck timeout.
    int decks=0,failed=0;
    double drop=0.,longest=0.;
    int steep=0;
    for (const auto& w:road.ways) for (const auto& k:w.spans) {
        if (k.tunnel || k.to-k.from<30.) continue;
        const double s=.5*(k.from+k.to);
        for (int dir:{1,-1}) {
            d.place(s,dir*road.travelLane(s),0.,dir);
            const auto before=d.update(1./60.,{});
            const bool slope=abs(road.at(s).grade)>.28;
            steep+=slope;
            const auto revision=p.trip.revision;
            d.stuck=3.6;
            p.recover(true);
            for (int i=0;i<12;++i) d.update(1./60.,{});
            const auto& c=d.q;
            ++decks;
            const auto at=road.at(c.s);
            const double floor=at.y+road.surface(c.s,c.u,at.bank);
            drop=max(drop,abs(c.ride.y-floor));
            longest=max(longest,abs(c.s-s));
            // On a steep grade the safe lane can be several metres
            // higher. It must be on this deck and safe to stop on.
            if (revision==p.trip.revision || road.stretch(c.s)!=&k || road.below(c) ||
                !d.sane() || abs(c.ride.y-floor)>.45 || abs(at.grade)>.28 ||
                abs(c.s-s)>(slope?30.:12.)) {
                if (++failed<=6) cerr<<"  bridge "<<w.name<<" s "<<s-w.base<<" now "<<road.way(c.s).name
                                     <<" delta "<<c.s-s<<" height "<<c.ride.y-before.pos.y<<endl;
            }
        }
    }
    cerr<<"Bridge recoveries "<<decks<<" failures "<<failed<<" max above/below deck "<<drop
        <<" m steep starts "<<steep<<" max shift "<<longest<<" m"<<endl;
    require(decks && !failed,"Recovery left the bridge");
    const double crossing=road.on("most",934.);
    const auto a=road.at(crossing);
    p.stand(a.x+a.hz*1.13,a.z-a.hx*1.13,atan2(-a.hz,-a.hx),0.,a.y);
    const auto car=d.update(.05,{});
    cerr<<"Layered crossing "<<road.way(car.s).name<<" vertical error "<<car.pos.y-a.y<<endl;
    require(abs(car.s-crossing)<1. && abs(car.pos.y-a.y)<.6,"Lost road above D8");
    const auto bore=road.on("most",1522.);
    const auto t=road.at(bore);
    const double forest=road.world.height(t.x,t.z);
    require(forest>t.y+100. && !road.carries({bore,0.,0.},forest) &&
            road.carries({bore,0.,0.},t.y),"Mountain and bore confused");
    p.stand(t.x,t.z,atan2(t.hz,t.hx),0.,forest);
    require(abs(d.q.pos.y-forest)<.18,"Forest position sent into bore");
    // Here the hillside rises more than a metre per horizontal metre.
    // Check the settled body against the footprint, not just its centre.
    double lo=forest,hi=forest;
    for (double x:{-d.q.tail(),0.,d.q.nose()}) for (double z:{-d.q.width(),0.,d.q.width()}) {
        const double ground=road.world.height(t.x+t.hx*x-t.hz*z,t.z+t.hz*x+t.hx*z);
        lo=min(lo,ground);
        hi=max(hi,ground);
    }
    const auto hill=d.update(.05,{});
    cerr<<"Ground over bore "<<forest-t.y<<" m, footprint "<<lo<<".."<<hi<<" m, car "<<hill.pos.y<<" m"<<endl;
    require(d.sane() && hill.pos.y>lo-.3 && hill.pos.y<hi+.65,"Lost surface on hillside");
}

// Independent of the drive controller. Move the lens up from the driver's
// height and check the wall-side orbit, including the last part of retraction.
static void checkBoreCameras(Player& p) {
    auto& d=p.driver;
    auto& road=p.road;
    p.trip.saveFile="tests/bore-view.json";
    p.action(Take);
    int count=0,out=0,photo=0;
    double high=0.,ceiling=0.;
    for (const auto& w:road.ways) for (const auto& k:w.spans) if (k.tunnel) {
        const double s=(k.from+k.to)*.5;
        const auto a=road.at(s);
        // Leave the motorway divider unobstructed. The same offset is
        // inside the clear span of the narrowest single carriageway.
        d.place(s,1.55,0.,1);
        road.finish(d.q);
        const Car middle=d.update(1./60.,{});
        PhotoCamera cam;
        cam.begin({middle.pos+V(0,1.4,0), middle.pos+V(a.hx,1.4,a.hz),0,51});
        bool keys[256]{};
        keys['E']=keys[VK_SHIFT]=true;
        for(int i=0;i<37;i++) cam.move(1./60.,keys,middle,road);
        double top=cam.pose.pos.y-a.y;
        ceiling=max(ceiling,top);
        const double arch=2.108+4.092*sqrt(1.-pow(1.55/(a.hw+1.05),2.));
        if (top>arch-.10 || top<arch-.85) {
            ++photo;
            cerr<<"  photo "<<w.name<<" s "<<s-w.base<<" height "<<top<<" vault "<<arch<<endl;
        }
        for (double side:{1.,-1.}) {
            d.place(s,side*(a.hw-.24),0.,1);
            road.finish(d.q);
            auto c=d.update(1./60.,{});
            for (auto view:{Camera::Chase,Camera::Far,Camera::Drone}) {
                Camera orbit{road};
                orbit.view=view;
                orbit.update(1./60.,c,0.,{});
                orbit.mouse(side*-635.,340.);
                for (int i=0;i<45;++i) {
                    const auto pos=orbit.update(1./60.,c,i/60.,{}).pos;
                    const auto spot=road.nearest(pos.x,pos.z,a.y);
                    const auto r=road.at(spot.s);
                    const double u=abs(spot.u)/(r.hw+1.05);
                    const double roof=2.108+4.092*sqrt(max(0.,1.-u*u));
                    ++count;
                    if (pos.y>r.y+roof-.06 || u>1. || pos.y<r.y+.06 || !isfinite(pos.y)) {
                        if (++out<5) cerr<<"  orbit "<<w.name<<" view "<<int(view)<<" side "<<side<<" u "<<u<<" y "<<pos.y-r.y<<" roof "<<roof<<endl;
                    }
                    high=max(high,pos.y-a.y);
                }
            }
        }
    }
    cerr<<"Tunnel camera orbit samples "<<count<<" outside "<<out<<" highest "<<high<<" m, photo failures "<<photo<<" highest "<<ceiling<<" m"<<endl;
    require(count && !out && !photo,"Camera left the tunnel");
}

static void driveBores(Player& p) {
    const auto& road=p.road;
    auto& d=p.driver;
    p.trip.saveFile="tests/bore-drive.json";
    p.action(Take);
    p.trip.prefs.muted=p.trip.prefs.steering=p.trip.prefs.traction=true;
    p.traffic.quiet=true;
    for (auto& o:p.traffic.cars) o.visible=false;
    Foundry foundry("data/valtorre.vkit",1);
    foundry.order(4,{4,{},false},false);
    foundry.wait();
    uint32_t id;
    shared_ptr<Casting> body;
    require(foundry.take(id,body) && body,"Missing test car");
    p.mount(factory(4),*body);
    int passes=0,lost=0,frames=0,clipped=0;
    double total=0.,step=0.,speed=0.;
    for (const auto& w:road.ways) for (const auto& k:w.spans) if (k.tunnel)
    for (int dir:{1,-1}) {
        double a=max(k.from-58.,w.base+6.),b=min(k.to+58.,w.end()-6.);
        if (dir<0) swap(a,b);
        const auto course=roadCourse(road,{{a,b}},false);
        const auto& n=d.nature;
        Pilot hand;
        d.repair();
        d.place(a+dir*4.,dir*road.travelLane(a+dir*4.),12.,dir);
        const auto token=d.q.placement;
        Camera cam{road};
        cam.view=Camera::Drone;
        double y=road.at(d.q.s).y,prev=d.q.s,px=d.q.x,pz=d.q.z;
        bool entered=false, crossed=false;
        bool ok=false;
        for (int i=0;i<int((course.length/5.+12.)*60.);++i) {
            auto input=hand.drive(course,d.q,.5*(n.grip[0]+n.grip[1]),n.loose,.92,1./60.);
            auto c=d.update(1./60.,input);
            const auto eye=cam.update(1./60.,c,i/60.,{}).pos;
            const auto& q=d.q;
            ++frames;
            step=max(step,abs(q.ride.y-y));
            speed=max(speed,q.v);
            if (c.s>=k.from && c.s<=k.to) {
                entered=true;
                if ((dir>0 ? k.to-c.s : c.s-k.from)<2.) crossed=true;
                // On steep passes the road below the lens can be several
                // metres higher than the car. Test the vault at the lens.
                auto spot=road.nearest(eye.x,eye.z,c.pos.y);
                if (spot.s>k.from && spot.s<k.to) {
                    const auto r=road.at(spot.s);
                    const double u=abs(spot.u)/(r.hw+1.05);
                    const double roof=2.108+4.092*sqrt(max(0.,1.-u*u));
                    if (eye.y-r.y>roof-.05 || u>1. || !isfinite(eye.y)) {
                        if (++clipped<5) cerr<<"  drone "<<w.name<<" s "<<c.s-w.base<<" height "<<eye.y-r.y<<" roof "<<roof<<endl;
                    }
                }
            }
            // A crossing can change the nearest road number on the
            // approaches. Require continuous motion and the actual bore.
            if (!d.sane() || q.placement!=token || abs(q.ride.y-y)>.62 || hypot(q.x-px,q.z-pz)>2.8 ||
                (entered && !crossed && (q.s<k.from-2. || q.s>k.to+2.)) ||
                abs(q.ride.y-road.at(q.s).y)>1.5 || abs(q.u)>road.at(q.s).hw+1.) break;
            px=q.x; pz=q.z; y=q.ride.y;
            prev=q.s;
            if (crossed && &road.way(prev)==&w && (b-prev)*dir<=12.) {ok=true;break;}
        }
        if (!ok) cerr<<"  lost "<<w.name<<" at "<<prev-w.base<<" now "<<road.way(d.q.s).name<<" s "<<d.q.s-road.way(d.q.s).base<<" dir "<<dir<<" y "<<d.q.ride.y<<" step "<<d.q.ride.y-y<<" u "<<d.q.u<<" v "<<d.q.v<<endl;
        else total+=k.to-k.from;
        ++passes;
        lost+=!ok;
    }
    cerr<<"Bore drives "<<passes<<" completed "<<passes-lost<<" metres under cover "<<total<<" frames "<<frames
        <<" max km/h "<<speed*3.6<<" vertical step "<<step<<" m high camera "<<clipped<<endl;
    require(passes && !lost && !clipped,"Bore traversal failed");
}
