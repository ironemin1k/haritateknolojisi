// Real car-to-landscape contacts. Only the initial pose and velocity are
// prescribed; no test writes to the tree damage state.
static bool stemCheck(Player& p, const string& op, istringstream& row) {
    auto& world=p.road.world;
    auto& farm=p.traffic.farm;
    const auto& trees=world.wild.stands[WildSurvey::Trees];
    size_t tree;
    if (!(row>>tree) || tree>=trees.count) throw runtime_error("Invalid tree index");
    const auto& plant=trees.data.at(tree);
    const V foot(plant.p);
    world.grow(foot.x,foot.z);
    for (int id: world.cells.at(world.key(foot.x,foot.z))) {
        const auto& o=world.objects[id];
        if (o.buffer!=WildSurvey::buffer || o.first!=int(tree) || o.kind!="tree") continue;
        if (op=="stem") {
            double speed, heading, distance;
            if (!(row>>speed>>heading>>distance) || distance<2.5 || distance>80. || abs(speed)>360.)
                throw runtime_error("stem INDEX KMH HEADING DISTANCE");
            const double angle=heading*pi/180.;
            const V from=foot-distance*V(cos(angle),0.,sin(angle));
            p.stand(from.x,from.z,angle,speed/3.6);
            cerr<<"STEM "<<tree<<" "<<world.wild.bodies.at(plant.kind()).name<<" radius "<<o.half.x
                <<" height "<<2.*o.half.y<<" threshold "<<o.energy<<" at "<<foot.x<<" "<<foot.y<<" "<<foot.z<<" kmh "<<speed<<endl;
            return true;
        }
        string label;
        double a,b;
        if (!(row>>label>>a>>b) || a<0. || b>1. || a>b)
            throw runtime_error("bark INDEX LABEL LOW HIGH");
        const auto it=farm.impacts.find(id);
        const Farm::Blow intact{};
        const auto& hit=it==farm.impacts.end()?intact:it->second;
        const double hinge=hit.broken()?hit.strike.y-foot.y:0.;
        const double clearance=hit.broken()?hit.base.y-o.half.x-p.road.ground(hit.base.x,hit.base.z):0.;
        const bool free=hit.broken() && hypot(hit.base.x-foot.x,hit.base.z-foot.z)>2.*o.half.x;
        const bool landed=!farm.falling.contains(id);
        const bool grounded=!free || !landed || abs(clearance)<.01;
        const double stump=farm.trunkLift(foot.x,foot.z,foot.y);
        const bool held=!hit.broken() || (hinge>=.259 && hinge<=1.101 && abs(hit.lift)<.001 && stump>.01);
        const bool ok=held && grounded && hit.damage>=a && hit.damage<=b && isfinite(hit.tilt+hit.lift+hit.spin);
        cerr<<(ok?"ok ":"FAIL ")<<"BARK "<<label<<" damage "<<hit.damage<<" strongest "<<hit.strongest
            <<" broken "<<hit.broken()<<" hinge "<<hinge<<" stump "<<stump<<" clearance "<<clearance<<" landed "<<(landed && hit.broken())<<" tilt "<<hit.tilt
            <<" lift "<<hit.lift<<" fragments "<<farm.fragments.size()<<" carKmh "<<p.driver.q.v*3.6<<endl;
        return ok;
    }
    throw runtime_error("Tree missing from the contact grid");
}
