// Contact shapes shared by the ground, the breakage and the car.
#pragma once
#include "scene.h"
#include "surface.h"
namespace coast {

namespace {
const V up(0, 1, 0);
// Mesher::boulder writes 18 quads followed by the eight triangular
// chamfers. Tunnel backing and the pass's separate rocks use other meshes.
bool cutRock(const Road::Landscape::Object& o) {
    return o.kind == "rock" && o.count == 96;
}

} // namespace
} // namespace coast
