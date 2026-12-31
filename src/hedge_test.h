#pragma once
// F1 #13: the planted strip at the back of the Sinj filling station.
static void checkHedge(Player& p) {
    const auto& rows=p.road.world.wild.hedges;
    const V spot(-682.34829,482.67336,-4647.65586);
    require(rows.size()>1500,"Missing planted strips");
    const auto& plant=*min_element(rows.begin(),rows.end(),[&](const auto& a,const auto& b){
        return length(a.at-spot)<length(b.at-spot);
    });
    require(length(plant.at-spot)<1. && abs(plant.height-1.2)<.03,"Sinj hedge alignment");
    auto& lom=p.traffic.lom;
    Car c=p.driver.q;
    c.ride.active=false,c.ghost=c.protection=c.vy=c.r=c.ride.vy=0.;
    auto set=[&](V pos) { c.x=pos.x,c.z=pos.z,c.pos=pos; };
    const V side(sin(plant.yaw),0.,cos(plant.yaw));
    auto chips=[&] {
        vector<Lom::Chip> draw;
        lom.draw(spot,35.,draw,[](V,double){return true;});
        int count=0;
        for (auto& bit:draw) if (bit.size.w==float(Lom::Crown)) {
            ++count;
            require(isfinite(bit.a.w+bit.b.w+bit.c.w) && bit.size.x>0.f,"Invalid leaf pose");
        }
        return count;
    };
    const int fresh=chips();
    require(fresh>100,"Missing hedge detail");
    c.h=-plant.yaw-pi*.5,c.v=1.2;
    set(plant.at+side*(c.nose()+plant.width+.18));
    lom.meet(c,1./60.);
    require(lom.holes.empty() && !lom.smashed,"Hedge moved across a gap");
    set(plant.at+side*(c.nose()+plant.width-.07));
    auto touch=lom.meet(c,1./60.);
    require(!lom.holes.empty() && !lom.smashed && !touch.wall,"Shallow brush should flex");
    lom.clock+=1.8;
    require(chips()>=fresh,"Brush failed to regrow");
    int count=0,least=100,most=0;
    double minLoss=100.,maxLoss=0.;
    for (int hz:{30,60,120}) for (double speed:{1.1,7.6,16.,28.}) for (double offset:{-.26,0.,.34}) {
        lom.forget();
        c.h=5.67760337+offset,c.v=speed;
        const V dir(cos(c.h),0.,sin(c.h));
        double loss=0.,wall=0.;
        for (double s=-4.;s<3.6;s+=speed/hz) {
            set(spot+dir*s);
            lom.clock+=1./hz;
            const auto result=lom.meet(c,1./hz);
            loss-=dot(dir,result.dv);
            wall+=result.wall;
            lom.step(1./hz,c.pos);
        }
        int leaves=0;
        for (const auto& b:lom.bodies) if (!b.parts.empty() && b.parts.front().layer==Lom::Leaf) ++leaves;
        auto damaged=[&]() {
            int n=0;
            const int ci=int(floor(spot.x/Lom::cell)),cj=int(floor(spot.z/Lom::cell));
            for (int i=ci-1;i<=ci+1;++i) for (int j=cj-1;j<=cj+1;++j)
                if (const auto* props=lom.around(i,j))
                    for (const auto& prop:*props) n+=prop.hedge>=0 && prop.broken;
            return n;
        };
        const int cut=damaged();
        require(lom.smashed==1,"One crossing should score once");
        const auto gaps=lom.holes.size();
        least=min(least,cut),most=max(most,cut);
        minLoss=min(minLoss,loss),maxLoss=max(maxLoss,loss);
        if (cut<2 || cut>9 || !leaves || wall || loss<.025 || loss>speed*.55)
            cerr<<"Hedge at "<<hz<<" Hz, speed "<<speed<<" angle "<<offset<<" cut "<<cut<<" leaves "<<leaves<<" rigid "<<wall<<" loss "<<loss<<endl;
        require(cut>=2 && cut<=9 && leaves && !wall && loss>.025 && loss<speed*.55,"Hedge response");
        c.v=-speed;
        for (double s=3.5;s>=-3.5;s-=speed/hz) {
            set(spot+dir*s);
            lom.meet(c,1./hz);
        }
        require(damaged()<=cut+1 && lom.smashed==1 && lom.holes.size()<=gaps+1,"Repeated break on the same opening");
        ++count;
    }
    lom.forget();
    require(lom.holes.empty() && lom.bodies.empty() && chips()==fresh,"Stale damage on reset");
    cerr<<"Sinj hedge "<<count<<" runs, snapped "<<least<<" to "<<most<<", resistance "<<minLoss<<" to "<<maxLoss
        <<" m/s, nearby crowns "<<fresh<<", shallow brush, reverse and reset passed"<<endl;
}
