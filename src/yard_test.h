#pragma once
#include "paving.h"
#include "spray.h"
#include "contact_fixture.h"
// Cross-check the visible ground with the material under the tyres and
// the particles emitted by wheels and by the landing of a free body.
static void checkYards(Player& p) {
    auto& d=p.driver;
    auto& q=d.q;
    const auto& road=p.road;
    const auto& map=road.world.wild;
    int capped=0,bare=0;
    double leak=0.,lost=0.;
    for(const auto& pit:map.pits) for(int i=-8;i<=8;i++) for(int j=-8;j<=8;j++) {
        const double x=pit.x+i,z=pit.z+j;
        const double raw=map.mire(x,z);
        if (raw<.1) continue;
        const double hard=hardGround(map,x,z),visible=exposedMire(map,x,z);
        if (hard>=.999) ++capped,leak=max(leak,visible);
        if (hard<=.001) ++bare,lost=max(lost,abs(raw-visible));
    }
    cerr<<"Pit samples "<<map.pits.size()<<" pits, covered "<<capped<<" uncovered "<<bare
        <<" peak mud on slab "<<leak<<" loss on open ground "<<lost<<endl;
    require(capped>0 && bare>500 && leak<.001 && lost<.001,"Pit covers yard or vanishes outdoors");
    int slabs=0,loose=0,services=0,spots=0;
    for (const auto& s:map.services) services+=hardGround(map,s.at.x,s.at.z)>.95;
    for (const auto& s:map.carParks) spots+=hardGround(map,s.at.x,s.at.z)>.95;
    cerr<<"Paving coverage services "<<services<<"/"<<map.services.size()<<" bays "<<spots<<"/"<<map.carParks.size()<<endl;
    double maxDirt=0.,maxRough=0.,minWet=1.;
    size_t onHard=0,onDirt=0;
    for (auto at:{V(-535.,482.69,-4617.4),V(-679.82,482.69,-4633.14),V(-513.74,482.69,-4619.32)}) {
        const auto near_=road.nearest(at.x,at.z,at.y);
        const auto n=road.at(near_.s);
        for (int k=-5;k<=5;++k) {
            q.x=at.x+k*.45,q.z=at.z,q.h=k*.7;
            q.s=near_.s,q.u=(q.z-n.z)*n.hx-(q.x-n.x)*n.hz;
            q.pos=V(q.x,at.y,q.z);
            const auto tyres=road.footprint(q.s,q.u,q.h,false,false,.82,&q);
            maxDirt=max(maxDirt,tyres.dirt);
            for (int i=0;i<4;++i) {
                maxRough=max(maxRough,tyres.rough[i]);
                minWet=min(minWet,tyres.wet[i]);
            }
            Spray spray(road);
            spray.burst(q.pos,V(8.,0.,0.),1.);
            q.frame=trans(q.x,at.y,q.z)*ry(-q.h);
            q.v=14.,q.vy=1.,q.r=.1;
            q.stance.on=true,q.stance.axle[0]=1.28,q.stance.axle[1]=-1.28;
            q.stance.track[0]=q.stance.track[1]=.79;
            for (int i=0;i<4;++i) q.ride.load[i]=1.,q.drive[i].speed=21.;
            for (int i=0;i<8;++i) spray.tear(q,1./60.);
            vector<Spray::Bit> solid,clouds;
            spray.collect(q.pos,solid,clouds);
            onHard+=solid.size()+clouds.size();
            ++slabs;
        }
        cerr<<"Apron "<<at.x<<","<<at.z<<" mask "<<hardGround(map,at.x,at.z)<<" cumulative dirt "<<maxDirt
            <<" roughness "<<maxRough<<" wet "<<minWet<<" particles "<<onHard<<endl;
    }
    for (const auto& w:road.ways) {
        if (w.kind!=Road::Gravel || w.end()-w.base<50.) continue;
        const double s=.5*(w.base+w.end());
        const auto n=road.at(s);
        const V point(n.x,n.y,n.z);
        const auto tyres=road.footprint(s,0.,atan2(n.hz,n.hx));
        if (tyres.dirt<.2) continue;
        Spray spray(road);
        spray.burst(point,V(8.,0.,0.),1.);
        vector<Spray::Bit> solid,clouds;
        spray.collect(point,solid,clouds);
        onDirt+=solid.size()+clouds.size();
        ++loose;
    }
    cerr<<"Concrete "<<slabs<<" loose emissions "<<onHard<<" gravel "<<loose<<" loose emissions "<<onDirt<<endl;
    require(maxDirt<.01 && maxRough<.01 && minWet>.25 && !onHard && loose && onDirt>0,"Pavement and spray disagree");
}

static void checkParkedMass(Player& p) {
    ImpactReading reading;
    auto& d=p.driver;
    const V lot(-535.,482.69,-4617.4);
    double heavy=0.,light=0.,error=0.,yaw=0.,worst=0.;
    int cases=0;
    d.nature.on=true;
    for (const auto& model:catalogue()) for (double side:{0.,1.1,-1.1}) for (int dir:{1,-1}) {
        d.repair();
        auto& q=d.q;
        Vehicle b{};
        b.livery.recipe=model.recipe;
        b.parked=true,b.visible=true,b.length=2.32,b.width=.94,b.tall=1.46;
        b.m=b.body=trans(lot.x,lot.y,lot.z)*ry(-pi*.5);
        require(abs(b.tons()-model.mass)<.001,"Wrong parked vehicle mass");
        q.h=dir==1?0.:pi,q.v=11.,q.vy=q.r=0.;
        q.x=lot.x-dir*(b.width+q.nose()-.06),q.z=lot.z+side,q.pos=V(q.x,lot.y,q.z);
        const V momentum(dir*q.v*q.impactMass,0.,0.);
        d.meetRacer(b);
        worst=max(worst,reading.depth(d,b));
        error=max(error,length(momentum-b.velocity*b.tons()-V(dir*q.v,0.,dir*q.vy)*q.impactMass));
        if (!side && dir==1) {
            if (model.recipe==15) light=b.velocity.x;
            if (model.recipe==8) heavy=b.velocity.x;
        }
        if (side) {
            require(side*b.spin*dir<0.,"Parked car turned the wrong way");
            yaw=max(yaw,abs(b.spin));
        }
        require(b.wreck && b.wreck->worst>0. && q.v<11. && b.velocity.x*dir>0.,"Missing parked impact");
        ++cases;
    }
    cerr<<"Parked fleet "<<cases<<" strikes at 11 m/s, Garzetta "<<light<<" m/s Renna "<<heavy
        <<" m/s, residual "<<worst<<" m, momentum error "<<error<<" kg m/s, yaw "<<yaw<<" rad/s"<<endl;
    reading.check();
    require(cases==102 && light>heavy && heavy>.1 && error<.001 && worst<.001,"Fleet response");
}
