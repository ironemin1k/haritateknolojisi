#pragma once
#include "surface.h"
struct RoadSamples {
    int pools=0;
    double deepest=0.;
};
static RoadSamples measureExit(const Road& road,double storage) {
    RoadSamples result;
    auto sample=[&](double local,double offset) {
        const double s=road.on("d8d",local);
        const auto p=road.at(s);
        return road.footprint(s,offset,atan2(p.hz,p.hx),false,false,storage).film;
    };
    for(double depth:sample(7713.928,1.5346)) require(depth<1.e-8,"Film under tunnel roof");
    for(int i=0;i<200;++i) {
        for(double depth:sample(7740.+.5*i,1.5)) {
            require(depth>=0. && depth<=.009001,"Unphysical tarmac depth");
            result.deepest=max(result.deepest,1000.*depth);
            result.pools+=depth>.0006;
        }
    }
    return result;
}
static void checkWeather(const Road& road) {
    double reference=0.;
    for (int hz:{30,60,120}) {
        WeatherField w;
        double rain=0.,water=0.;
        auto run=[&](int seconds,int sky,double hour) {
            for (int step=0;step<seconds*hz;++step) {
                const double prior=water;
                w.advance(1./hz,sky,hour,-1750.,-3100.,rain,water);
                require(water>=0. && water<=1. && abs(water-prior)<=.043/hz,"Weather discontinuity");
            }
            return water;
        };
        const double start=run(3,3,14.);
        const double wet=run(9,3,14.);
        const double saturated=run(33,3,14.);
        const double linger=run(10,1,14.);
        const double dry=run(55,1,14.);
        const auto early=measureExit(road,start), forming=measureExit(road,wet), full=measureExit(road,saturated);
        const auto clearing=measureExit(road,linger), late=measureExit(road,dry);
        cerr<<"D8 "<<hz<<" Hz >0.6mm of 800 contacts / peak mm:";
        for(const auto s:{early,forming,full,clearing,late}) cerr<<" "<<s.pools<<"/"<<s.deepest;
        cerr<<endl;
        require(early.pools==0 && early.deepest<forming.deepest && forming.deepest<full.deepest &&
                full.pools>forming.pools && clearing.pools<full.pools && clearing.deepest>late.deepest && !late.pools,
                "D8 water growth or run-off");
        cerr<<"Storm "<<hz<<" Hz: saturation after 3/12/45 s "<<start<<" "<<wet<<" "<<saturated
            <<", after clearing 10/65 s "<<linger<<" "<<dry<<endl;
        require(start<.1 && wet>.28 && wet<.44 && saturated>.8 && linger>.58 && linger<saturated && dry<.28,
                "Pool fill or drainage rate");
        if (reference) require(abs(reference-saturated)<.0001,"Weather frame rate dependence");
        reference=saturated;
        require(road.surfaceWater(road.on("d8d",7714.),1.5,saturated)==0. &&
                road.surfaceWater(road.on("d8d",7761.),1.5,saturated)>.45,"Road cover at Baska Voda");
        // At the first lattice node this time gives light precipitation.
        w={};rain=water=0.;
        const double advance=3100.*.00057+.21*sin(-1750.*.0017-3100.*.0007)-1750.*.000063;
        const double drizzle=run(60,0,14.21-advance);
        const auto light=measureExit(road,drizzle);
        cerr<<"D8 light rain >0.6mm of 800 contacts / peak mm: "<<light.pools<<"/"<<light.deepest<<endl;
        require(!light.pools && light.deepest<.32,"Drizzle made standing water");
        cerr<<"Drizzle "<<hz<<" Hz: rain "<<rain<<" saturation "<<drizzle<<endl;
        require(rain>.1 && rain<.2 && drizzle<.16 && w.active,"Light rain filled puddles");
        const auto local=w.at(-1750.,-3100.);
        require(abs(local[1]-drizzle)<.0001,"Moving front lost local saturation");
    }
    cerr<<"Weather test passed"<<endl;
}
