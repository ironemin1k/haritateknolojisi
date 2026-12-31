#pragma once
#include "wild.h"
// The raised ground of shaders/relief.wgsl once more, for tyres, bodies and the camera: rubble that rises out of the turf, ledges
// and corners of rock. It reads the same maps and scans at the same coarseness as the corner of the net right beside the eye, so
// that a wheel rests on what is seen. Every change in relief.wgsl belongs here as well.
namespace coast {
class Relief {
  public:
    Relief(const WildSurvey& survey);
    ~Relief();
    // Height of the skin above the plain survey at a place; 0 on roads and in towns.
    double rise(double x, double z) const;  // from the corners worked out so far, quick
    double exact(double x, double z) const;
    double wood(double x, double z) const; // how much canopy stands over a place
    // Where a point of the plain survey is moved to.
    glm::dvec3 raised(const glm::dvec3& w) const;

  private:
    struct Impl;
    std::unique_ptr<Impl> impl;
};
} // namespace coast
