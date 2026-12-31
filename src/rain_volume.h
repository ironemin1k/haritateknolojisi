#pragma once
#include <glm/glm.hpp>
#include <cmath>

namespace coast {
// The field is periodic in XZ. Integrate its displacement: multiplying
// the latest gust by world time would teleport every particle at once.
struct RainVolume {
    static constexpr double span=27.;
    glm::dvec2 offset{}, velocity{};
    double time=-1.;
    void step(double now,glm::dvec3 air) {
        const glm::dvec2 target(air.x,air.z);
        if(time<0. || now<time) {
            offset={};
            velocity=target;
        } else {
            // Analytic drag response for one interval of constant wind.
            const double dt=now-time, tau=.34, k=-std::expm1(-dt/tau);
            offset+=dt*target+(tau*k)*(velocity-target);
            offset-=span*glm::floor(offset/span);
            velocity+=k*(target-velocity);
        }
        time=now;
    }
};
}
