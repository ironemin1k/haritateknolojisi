#pragma once
#include "rainfilm.h"
#include "foundry.h"

static void checkRainFilm() {
    using glm::vec2;
    for(int hz:{30,60,120,144}) {
        RainVolume rain, second;
        rain.step(0.,{12.,0.,-8.});
        second.step(0.,{-3.,0.,0.});
        for(int i=1;i<=4*hz;++i) rain.step(double(i)/hz,{-6.,0.,4.});
        const double response=.34*(1.-exp(-4./.34));
        const glm::dvec2 distance(27.-24.+18.*response,16.-12.*response);
        require(length(rain.offset-distance)<1.e-8 && rain.velocity.x<0.,"Wind-dependent rain drift changed with refresh rate");
        second.step(4.,{-3.,0.,0.});
        const auto fixed=rain.offset;
        rain.step(4.,{16.,0.,0.});
        require(rain.offset==fixed && abs(second.offset.x-15.)<1.e-8,"Photo or second driver moved falling rain");
        rain.step(.1,{0.,0.,0.});
        require(length(rain.offset)==0.,"Rewind inherited rain offset");
        cerr<<"RAIN "<<hz<<" Hz, displacement mod 27 m after reversal "<<fixed.x<<", "<<fixed.y<<endl;
    }
    Casting profile{};
    profile.low={-2.,.1,-.92};
    profile.high={2.,1.49,.92};
    profile.halfWidth=.92;
    profile.panes[0]={{{.79f,.89f,-.76f},{}},{{.27f,1.36f,.76f},{}}};
    RainFilm pair;
    pair.fit(profile);
    pair.drops={{{0.f,.2f},{.4f,0.f},8.f,1.f,0.f,0},
                {{.001f,.2f},{0.f,.5f},2.f,1.f,0.f,0},
                {{.001f,.2f},{},3.f,1.f,0.f,1}};
    pair.join();
    require(pair.drops.size()==2 && pair.merges==1 && pair.drops[0].volume==10.f &&
            length(pair.drops[0].velocity-vec2(.32f,.10f))<.00001f && pair.drops[1].volume==3.f,
            "Lost volume, momentum or pane boundary during coalescence");
    pair.drops={{{0.f,.209f},{},1000.f,1.f,0.f,0},
                {{0.f,.225f},{},512.f,1.f,0.f,0}};
    pair.join();
    require(pair.drops.size()==1 && pair.drops.front().volume==1512.f,
            "Large drops across a grid cell failed to merge");
    for(float wind:{0.f,36.f,-36.f}) {
        RainFilm parcel;
        parcel.fit(profile);
        parcel.drops.push_back({{0.f,.21f},{},27.f,1.f,0.f,0});
        for(int i=0;i<14;++i) parcel.step(0.f,vec2(0.f,wind),vec2(0.f));
        const float at=parcel.drops.front().at.y;
        cerr<<"BEAD relative airflow "<<wind<<" m/s, travel "<<1000.f*(at-.21f)<<" mm"<<endl;
        require(wind>0.f ? at>.24f : at<.18f,"Unexpected flow direction");
    }
    RainFilm blade;
    blade.fit(profile);
    blade.drops.push_back({blade.blades[0].pivot+vec2(.21f,.085f),{},1.f,1.f,0.f,0});
    for(int i=0;i<=20;++i) blade.step(float(i)/80.f,vec2(0.f),vec2(0.f));
    require(blade.swept && blade.drops.size()==1 && blade.drops[0].at.y>.16f,"Wiper did not transport water");
    size_t reference=0;
    for(int rate:{30,60,120,144}) {
        Frame f;
        f.car.frame=M(1.);
        f.clock.rain=1.;
        f.livery.recipe=6;
        RainFilm film;
        for(int i=0;i<=rate*3;++i) {
            f.t=double(i)/rate;
            film.update(f,profile,0.);
        }
        const size_t n=film.drops.size();
        for(const auto& drop:film.drops)
            require(abs(drop.mm-cbrtf(drop.volume))<.00001f,"Radius differs from water volume");
        cerr<<"FILM "<<rate<<" Hz: "<<n<<" drops, merged "<<film.merges<<" drained "<<film.drained<<endl;
        require(n>300 && n<=RainFilm::capacity && film.merges>0 && film.splats.size()==n && (!reference || reference==n),
                "Step count or population depends on refresh rate");
        reference=n;
        require(!film.update(f,profile,0.) && film.drops.size()==n,"Water moves in paused photo");
        if(rate==30) {
            for(int i=1;i<=45;++i) {
                f.t+=1.;
                film.update(f,profile,1.);
            }
            require(film.drops.empty() && !film.layout.shell.w && film.splats.empty(),"Sheltered car never dried");
        } else {
            f.t=.5;
            film.update(f,profile,1.);
            require(film.drops.empty(),"Rewind inherited water from future");
        }
    }
    for(int mode=0;mode<5;++mode){
        RainFilm s;
        Frame f;
        Wake wash;
        f.livery.recipe=6;
        auto& c=f.car;
        c.v=mode==0 ? 3. : mode==2 ? -22. : 22.;
        if(mode==3) {
            f.wreck=make_shared<Wreck>();
            f.wreck->glass[0]=1.;
            f.wreck->panel[Wreck::Hood].gone=true;
        }
        for(int i=0;i<100;++i){
            f.t=i/double(RainFilm::hz);
            c.frame=c.body=trans(f.t*c.v,0.,0.);
            for(int j=0;j<2;++j){
                auto& jet=wash.previous[4+j];
                const float d=mode==4 ? .003f : .19f;
                jet.point={c.v*f.t+2.,d,j?.38f:-.38f,d};
                jet.flow={1.f,0.f,abs(c.v),mode==0||mode==4 ? 1.f : 6.8f};
                jet.face.z=i<33 ? .82f : 0.f;
                c.patch[j].spray=jet.face.z;
                c.patch[j].water=d;
            }
            c.sweepGlass(1./RainFilm::hz,0.,0.,0.);
            s.update(f,profile,0.,&wash);
        }
        cerr<<"BOW case "<<mode<<" windshield "<<s.glassLandings<<" bonnet "<<s.bonnetLandings<<" wiper "<<c.wiper<<endl;
        if(mode==1) require(s.glassLandings>10 && s.bonnetLandings>10 && c.wiper>0.,"Dry glass after a deep ford");
        else require(!s.glassLandings && !s.bonnetLandings && (mode==3 || c.wiper==0.),"Unexpected bow wash");
    }
    Wreck pane;
    pane.fit(2.,2.,.95,1.44);
    for(double z:{-.45,.45}) pane.hit({2.,.48,z},{-1.,0.,0.},9.,.22);
    const auto& centres=pane.glassHits[0];
    cerr<<"FRACTURE front z/work "<<centres[0].z<<"/"<<centres[0].w<<" "<<centres[1].z<<"/"<<centres[1].w<<endl;
    require(centres[0].z<-.44 && centres[1].z>.44 && centres[0].w>.05 && centres[1].w>.05 &&
            pane.glass[0]>.15 && pane.glass[0]<.9,"Two front impacts should leave separate stars");
    require(pane.glass[3]==0.,"Front bumper transmitted false roof damage to rear");
    pane.hit({.23,1.44,0.},{0.,-1.,0.},24.,1.);
    require(pane.glass[0]>.9,"True roof crush failed to dislodge windscreen");
    pane.fit(2.,2.,.95,1.44);
    require(!pane.glassHits[0][0].w && !pane.glassHits[0][1].w,"Serviced glass still carries damage");
    cerr<<"Rain film and impact tests passed"<<endl;
}
