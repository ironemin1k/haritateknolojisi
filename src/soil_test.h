#pragma once
#include "soil_scene.h"
static void checkImprints() {
    Imprint ground;
    using P=glm::dvec2;
    // Start on the negative side, across x=0, in a row that straddles z=0.
    double worst=0.;
    for(int i=0;i<20;++i)
        ground.roll(P(-1.+i*.1,.025),P(-1.+(i+1)*.1,.025),.13,.071,.8,.92,i*.1,1.);
    for(int i=-20;i<20;++i) {
        const auto* t=ground.find(Imprint::key(i<0?-1:0,0));
        require(t!=nullptr,"Lost the imprint at a tile boundary");
        const auto& foot=t->tread[(i+64)%64];
        require(foot.side==128 && foot.direction==0 && foot.grip>=252,"Invalid stamped tyre coordinates");
        worst=max(worst,abs(remainder(foot.phase*Imprint::period/256.-(1.+(i+.5)*.05),Imprint::period)));
    }
    require(worst<.00082,"Phase jumped in a corner or across the origin");
    // A new cut overlays the old one at right angles, without damaging its bed.
    const double rut=ground.depth(.025,.025),churn=ground.churned(.025,.025);
    ground.roll(P(.025,-1.),P(.025,1.),.13,.049,0.,.8,0.,1.,325.);
    ground.roll(P(6.,-1.),P(6.,1.),.13,.049,0.,.8,0.,1.,2110.);
    auto height=[&]{return ground.depth(.025,.025)-rut;};
    double before=height();
    require(before>.046 && ground.depth(.025,.7)>.046,"Snow contact lost");
    Imprint::Layer resolved;
    ground.find(Imprint::key(0,0))->resolve(resolved);
    require(resolved.tread[0].direction==64,"New contact lost ownership at crossing");
    ground.thaw(.34,1800.);
    double fading=height();
    require(fading>.008 && fading<before-.008,"Compression failed to decay");
    ground.thaw(.90,1800.);
    require(height()==fading,"Snowfall resurrected an old groove");
    ground.thaw(0.,1800.);
    require(height()==0. && ground.depth(.025,.7)==0. && ground.churned(.025,.025)==churn,
            "Thaw left a hole or erased the underlying soil");
    const auto* t=ground.find(Imprint::key(0,0));
    t->resolve(resolved);
    require(!t->snow && resolved.tread[0].direction==0 && !resolved.t[14*64].press &&
            ground.depth(6.,0.)>.04 && ground.snowTiles()>0,"Snow line or tread restoration failed");
    ground.thaw(0.,2600.);
    require(!ground.snowTiles() && ground.depth(6.,0.)==0.,"Alpine snow survived complete thaw");
    cerr<<"Imprints phase error "<<worst*1000.<<" mm, snow "<<before<<" -> "<<fading
        <<" -> "<<height()<<" m, soil "<<rut<<" -> "<<ground.depth(.025,.025)<<" m"<<endl;
}
static void checkPanelDirt(Player& p) {
    p.stand(-560.91644,-4632.45406,-5.1938284,0.);
    auto& d=p.driver;
    auto& q=d.q;
    const auto clean=q;
    double peakRinsed=0.,weakest=1.,drift=0.;
    int count=0,spots=0;
    for (int hz:{30,60,120}) for(double speed:{-13.,0.,6.,13.,27.})
        for(int mask:{1,2,4,8,5,10,15}) {
        ++count;
        q=clean;
        scatterPass(d,speed,1.,mask,0,false,hz);
        const auto first=q.patch;
        q=clean;
        scatterPass(d,speed,1.,mask,0,false,hz);
        for (int k=0;k<4;k++) {
            require(first[k].splashes==q.patch[k].splashes,"Same trajectory changed the pattern");
            const bool active=speed!=0. && (mask&(1<<k));
            if (!active) {
                require(!first[k].splashSerial && first[k].deposit==0.,"Parked or clean wheel accumulating mud");
                continue;
            }
            weakest=min(weakest,first[k].deposit);
            for (const auto& m:first[k].splashes) if (m.z>0.f) {
                ++spots;
                require(m.x*speed<0. && m.y>.1 && m.y<1.1 && m.z<=1.f && m.w>0.f,"Invalid splash direction or strength");
            }
        }
        scatterPass(d,0.,2.,15,0,false,hz);
        for(int k=0;k<4;k++) for (int j=0;j<3;j++) {
            const auto m=q.patch[k].splashes[j],n=first[k].splashes[j];
            if(n.z>.01f) drift=max(drift,double(abs(m.x-n.x)+abs(m.y-n.y)+abs(m.w-n.w)));
        }
        q=clean;
        scatterPass(d,speed,1.,mask,1,false,hz);
        for(int k=0;k<4;k++) if(speed!=0. && (mask&(1<<k)))
            require(q.patch[k].splashes[0].w!=first[k].splashes[0].w,"Same plume at a different location");
        scatterPass(d,14.,3.,15,1,true,hz);
        for (const auto& wheel:q.patch) {
            peakRinsed=max(peakRinsed,wheel.deposit);
            for (const auto& m:wheel.splashes) peakRinsed=max(peakRinsed,double(m.z));
        }
    }
    q=clean;
    scatterPass(d,13.,2.,15,0);
    scatterPass(d,-13.,1.,15,0);
    for (const auto& w:q.patch) {
        bool back=false,front=false;
        for (const auto& m:w.splashes) if (m.z>.2) {
            front|=m.x>0.,back|=m.x<0.;
        }
        require(front && back,"Reversing removed or failed to add a plume");
    }
    cerr<<"Reversal retained forward and reverse splashes on four wheels"<<endl;
    q=clean;
    scatterPass(d,13.,1.15,15,0);
    const auto firstPass=q.patch;
    scatterPass(d,14.,3.,15,1,true);
    for(const auto& w:q.patch) for(const auto& t:w.splashes)
        require(t.w==0.f && t.z==0.f,"Rinsed panel retained a latent stain");
    scatterPass(d,13.,1.15,15,1);
    for(int i=0;i<4;++i) {
        const auto& a=firstPass[i];
        const auto& b=q.patch[i];
        require(b.splashSerial>a.splashSerial && b.splashes[0].w!=a.splashes[0].w,"Repeating pattern after wash");
    }
    const auto serial=q.patch[0].splashSerial;
    scatterPass(d,13.,4.,15,2);
    require(q.patch[0].splashSerial>serial,"Saturated wheel stopped throwing");
    cerr<<"Wash and re-entry changed every wheel, sustained throw "<<serial<<" -> "<<q.patch[0].splashSerial<<endl;
    cerr<<"Panel dirt "<<count<<" passes "<<spots<<" marks, minimum pickup "<<weakest
        <<" stationary drift "<<drift<<" maximum after wash "<<peakRinsed<<endl;
    require(weakest>.1 && spots>100 && drift<1e-6 && peakRinsed<.01,"Wheel pickup, attachment or wash failed");
}
