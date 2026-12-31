#pragma once
// Drive the real tyre / substrate transfer at a controlled speed, then
// return to the camera mark with the four contact histories intact.
static void scatterPass(Driver& d,double speed,double seconds,int mask,int route,bool wash=false,int hz=120) {
    auto& q=d.q;
    const Car before=q;
    auto ruts=move(d.ruts);
    const double time=d.surfaceTime,level=d.waterLevel;
    q.v=speed,q.vy=q.r=q.slip=0.,q.ride.flight=0.,q.ride.active=false;
    Road::Footprint ground{};
    for(int k=0;k<4;k++) {
        q.ride.support[k]=1.;
        q.drive[k].speed=speed;
        if (!(mask&(1<<k))) continue;
        ground.soil[k]=wash?0.:.96;
        ground.wet[k]=wash?1.:.88;
        ground.depth[k]=wash?.12:0.;
    }
    for(int tick=0;tick<int(seconds*hz+.5);tick++) {
        const double distance=speed*(tick+.5)/hz;
        q.x=before.x+cos(q.h)*distance+route*11.;
        q.z=before.z+sin(q.h)*distance+route*13.;
        d.terrainContacts(ground,1./hz);
    }
    const auto coat=q.patch;
    q=before,q.patch=coat;
    d.was.patch=coat;
    d.ruts=move(ruts),d.surfaceTime=time,d.waterLevel=level;
}
static inline void testPowder(Scene& scene,istringstream& row) {
    double x,y,z,radius;
    int minimum=0,maximum=10000;
    if (!(row>>x>>y>>z>>radius>>minimum>>maximum)) throw runtime_error("powder X Y Z radius minimum maximum");
    const V centre(x,y,z);
    vector<Spray::Bit> chunks,fine;
    scene.spray.collect(centre,chunks,fine);
    auto inRange=[&](const Spray::Bit& b, int kind) {
        return int(b.from.w)==kind && length(V(b.from)-centre)<radius;
    };
    int snow=0,clouds=0;
    for (const auto& b:chunks) snow+=inRange(b,Spray::Snow);
    for (const auto& b:fine) clouds+=inRange(b,Spray::SnowDust);
    cerr<<"POWDER at "<<centre.x<<","<<centre.y<<","<<centre.z<<" radius "<<radius<<" released "<<snow<<" clumps and "<<clouds<<" clouds"<<endl;
    if(snow+clouds<minimum || snow+clouds>maximum) throw runtime_error("Unexpected powder release");
}
static inline void testSnowprints(Player& p,istringstream& row) {
    const auto& ground=p.traffic.prints;
    const auto n=ground.snowTiles();
    int expected=-1;
    row>>expected;
    cerr<<"SNOWPRINTS "<<n<<" snow tiles, pack "<<p.trip.clock.snowpack<<" line "<<p.trip.clock.snowLine
        <<" m, cover here "<<p.traffic.cover(p.driver.q.ride.y)<<endl;
    if (expected>=0 && (n>0)!=(expected>0)) throw runtime_error("Unexpected snow imprint layer");
}
static inline void testClay(Player& p,istringstream& row) {
    double speed,seconds;
    int mask,route,wash=0;
    if(!(row>>speed>>seconds>>mask>>route)) throw runtime_error("clay mps seconds wheelMask pass [wash]");
    row>>wash;
    scatterPass(p.driver,speed,seconds,mask,route,wash!=0);
    cerr<<"CLAY "<<speed<<" m/s after "<<seconds<<" s, mask "<<mask<<" pass "<<route<<" wash "<<wash;
    for(auto& w:p.driver.q.patch)cerr<<" ["<<w.deposit<<" seed "<<w.splashes[0].w<<"]";
    cerr<<endl;
}
