#pragma once
#include <algorithm>
#include <array>
#include <cmath>
#include <glm/glm.hpp>

namespace coast {
// These are weather regimes. Championship results never enter the simulation.
struct Wind {
    enum Regime { Jugo = 1, Levant, Tramontana, Bura, Maestral };
    struct Mood {
        double heading, strength, gust, swell, chop, foam, cloud;
    };
    static Mood mood(int regime) {
        constexpr double e = .78539816339744831;
        switch (regime) {
            case Jugo:       return {-3.*e,1.14,.67,1.85,1.04,1.42,1.38};
            case Levant:     return {-4.*e,.72,.80,.82,.82,.76,.86};
            case Tramontana: return {2.*e,1.20,1.,1.04,1.18,1.45,1.60};
            case Bura:       return {3.*e,1.92,1.70,1.22,1.75,2.60,2.70};
            default:         return {.68*e,1.,1.,1.,1.,1.,1.};
        }
    }
    // Zero selects the forecast in the weather menu. No physical regime has ID zero.
    int selection() const { return manual; }
    int rank = Maestral;
    double clock = 0., clouds = 0.;
    static bool channel(const glm::dvec3& p, double margin=0.) {
        // Pag and the Velebit channel, from the island road up to Zavižan.
        const bool island = p.x < -3230.+margin && p.z > -4100.-margin && p.z < 165.+margin;
        const bool ridge = p.z <= -3250.+margin && p.x > -6350.-margin && p.x < -2910.+margin;
        return island || ridge;
    }
    static int forecast(const glm::dvec3& p, double rain, bool bridge, int previous=Maestral) {
        if (rain >= (previous==Jugo ? .085 : .18)) return Jugo;
        if (bridge || channel(p, previous==Bura ? 90. : 0.)) return Bura;
        if (p.y > (previous==Tramontana ? 610. : 690.)) return Tramontana;
        return Maestral;
    }
    void set(int choice,double seconds) {
        manual=std::clamp(choice,0,int(Maestral));
        turn(manual ? manual : local,seconds);
    }
    bool turning() const { return age < lasts; }
    double strength() const { return std::min(1.,blend().strength/1.92); }
    double heading() const { return blend().heading; }
    Mood blend() const {
        if (!turning()) return next;
        const double s=age/lasts, k=s*s*(3.-2.*s);
        const auto mix=[&](double a,double b){return a+(b-a)*k;};
        return {mix(was.heading,next.heading),mix(was.strength,next.strength),mix(was.gust,next.gust),
                mix(was.swell,next.swell),mix(was.chop,next.chop),mix(was.foam,next.foam),mix(was.cloud,next.cloud)};
    }
    glm::dvec3 at(double x, double z) const {
        const Mood m=blend();
        const double c=std::cos(m.heading), s=std::sin(m.heading);
        const double gust=std::sin(clock*.9-x*.019-z*.011)*std::sin(clock*.37+z*.013-x*.008);
        return glm::dvec3(c,0.,s)*(7.8*m.strength*(1.+.27*m.gust*gust));
    }
    void step(double dt,const glm::dvec3& viewer,double rain=0.,bool bridge=false) {
        if (dt<=0.) return;
        const bool cut=!ready || glm::distance(viewer,eye)>350.;
        eye=viewer;
        ready=true;
        coastHold=bridge ? 1.65 : std::max(0.,coastHold-dt);
        if (cut && !bridge) coastHold=0.;
        local=forecast(viewer,rain,coastHold>0.,cut ? Maestral : local);
        if (!manual && (local!=rank || (cut && turning())))
            turn(local,cut ? 0. : local==Bura ? 1.65 : 4.2);
        age=std::min(lasts,age+dt);
        clock+=dt;
        clouds+=dt*blend().cloud;
    }
    std::array<glm::vec4,4> pack(double) const {
        const Mood m=blend();
        const glm::vec4 air(m.strength,m.swell,m.chop,m.foam);
        // Same blend on both sides of the legacy front uniform. No wave of
        // still weather sweeps through the scene at the end of a duel.
        return {glm::vec4(std::cos(m.heading),std::sin(m.heading),clock,clouds),
                glm::vec4(1.f,0.f,1e7f,0.f),air,air};
    }
private:
    void turn(int to,double seconds) {
        was=blend();
        rank=to;
        next=mood(to);
        next.heading=was.heading+std::remainder(next.heading-was.heading,6.283185307179586);
        lasts=std::max(0.,seconds);
        age=0.;
    }
    glm::dvec3 eye{0.};
    int manual=0,local=Maestral;
    bool ready=false;
    Mood was=mood(Maestral),next=mood(Maestral);
    double age=0.,lasts=0.,coastHold=0.;
};
} // namespace coast
