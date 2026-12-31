#pragma once
#include "fauna.h"
// The bodies of the animals. Muscle and bone are laid down as rounded cones that melt into one another, and one closed skin is drawn over
// all of them, so nothing is stuck together from tubes. Every corner of the skin knows the two bones it follows.
namespace coast::flesh {
enum Bone { Trunk, Neck, Head, LegFL, LegFR, LegBL, LegBR, ShinFL, ShinFR, ShinBL, ShinBR, Tail, Bones };
enum Stuff { Coat, Dark, Pale, Horn, Eye, Beak, Comb, Tip, Hair };
struct Corner { glm::vec4 p, n; }; // place, how far it follows the first bone rather than the second | normal, bone + 16 x second bone + 256 x material
struct Body {
    vector<Corner> corners;
    vector<uint32_t> order;
    glm::vec4 joint[Bones]{};
};
Body body(int species, int level); // 0 close by, 2 far away
} // namespace coast::flesh
