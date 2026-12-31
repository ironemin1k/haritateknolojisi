// What stands along the roads of the country and gives way: how each thing is built, and where it belongs.
#include "lom.h"
#include <algorithm>
#include <cmath>
namespace coast {
using Q = glm::dquat;
using C3 = glm::vec3;
namespace {
Q turnY(double a) { return glm::angleAxis(a, V(0., 1., 0.)); }
Q turnZ(double a) { return glm::angleAxis(a, V(0., 0., 1.)); }
Q turnX(double a) { return glm::angleAxis(a, V(1., 0., 0.)); }
const C3 bare{1.45f, 1.30f, 1.10f}, grey{1.75f, 1.72f, 1.66f}, dark{.80f, .70f, .60f}, white{1.70f, 1.68f, 1.60f}, sea{.18f, .52f, .78f}, red{1.35f, .16f, .10f}, iron{.55f, .56f, .58f}, straw{1.f, .86f, .52f}, clay{1.f, .52f, .34f}, green{.30f, .55f, .22f}, sun{1.55f, 1.05f, .12f};
struct Builder {
    map<string, Lom::Plan> all;
    using P = Lom::Plan;
    void crate(P& p, V at, double yaw, int fruit, int ground = -1, double size = 1.) {
        // Two ends, slats, a floor, and what the garden gave on top.
        const Q t = turnY(yaw);
        const V half(.26 * size, .13 * size, .18 * size);
        const auto put = [&](V o, V h, C3 c = bare) { return p.add(at + t * o, h, Lom::Plank, c, 480., Lom::Box, t); };
        const int floor_ = put(V(0., .012, 0.), V(half.x, .010, half.z));
        if (ground < 0) p.tie(floor_, -1, 26.); else p.tie(floor_, ground, 26.);
        for (double s : {-1., 1.}) {
            const int end = put(V(s * half.x, half.y, 0.), V(.010, half.y, half.z));
            p.tie(end, floor_, 12.);
            for (double y : {.45, 1.45}) p.tie(put(V(0., half.y * y, s * half.z), V(half.x, half.y * .30, .007)), end, 7.);
        }
        static const C3 colours[]{{1.50f, .62f, .06f}, {1.55f, 1.25f, .16f}, {1.05f, .10f, .07f}, {.34f, .10f, .34f}, {.48f, .62f, .16f}};
        if (fruit >= 0)
            for (int i = 0; i < 4; ++i) for (int k = 0; k < 3; ++k) {
                const double r = .052 + .006 * ((i * 7 + k * 3) % 3);
                p.tie(p.add(at + t * V((i - 1.5) * .115 * size, half.y * 1.35 + ((i + k) % 2) * .03, (k - 1.) * .115 * size), V(r), Lom::Fruit, colours[fruit % 5] * (.85f + .1f * ((i + k) % 4)), 850., Lom::Ball), floor_, 1.4);
            }
    }
    void chair(P& p, V at, double yaw, C3 c) {
        const Q t = turnY(yaw);
        const auto put = [&](V o, V h, Q q = Q(1, 0, 0, 0)) { return p.add(at + t * o, h, Lom::Plank, c, 560., Lom::Box, t * q); };
        const int seat = put(V(0., .45, 0.), V(.21, .016, .21));
        for (double x : {-1., 1.}) for (double z : {-1., 1.}) { const int leg = put(V(x * .18, .22, z * .18), V(.018, .22, .018)); p.tie(leg, seat, 20.); if (x > 0. && z > 0.) p.tie(leg, -1, 6.); }
        const int back = put(V(-.20, .70, 0.), V(.014, .24, .20), turnZ(.10));
        p.tie(back, seat, 18.);
    }
    Builder() {
        auto start = [&](const char* n) -> P& { auto& p = all[n]; p.name = n; return p; };
        {   // Actual size and shape come from the surveyed planting.
            auto& p=start("hedge");
            p.add(V(0.,.52,0.),V(.36,.52,.35),Lom::Leaf,green,24.,Lom::Ball);
        }
        {   // three metres of rail fence; the next bay brings its own post
            auto& p = start("fence");
            const int post = p.add(V(-1.5, .50, 0.), V(.055, .62, .055), Lom::Log, grey, 620.);
            const int stub = p.add(V(1.5, .50, 0.), V(.05, .60, .05), Lom::Log, grey, 620.);
            p.tie(post, -1, 980.), p.tie(stub, -1, 900.);
            for (double y : {.38, .72, 1.02}) { const int r = p.add(V(0., y, .065), V(1.56, .050, .018), Lom::Plank, grey, 520., Lom::Box, turnZ(y == .72 ? .012 : -.008)); p.tie(r, post, 210.), p.tie(r, stub, 200.); }
        }
        {
            auto& p = start("picket");
            const int a = p.add(V(-1.2, .48, 0.), V(.04, .56, .04), Lom::Plank, white, 560.), b = p.add(V(1.2, .48, 0.), V(.04, .56, .04), Lom::Plank, white, 560.);
            p.tie(a, -1, 700.), p.tie(b, -1, 700.);
            int rail[2];
            for (int k : {0, 1}) rail[k] = p.add(V(0., .30 + .42 * k, 0.), V(1.24, .030, .016), Lom::Plank, white, 520.), p.tie(rail[k], a, 150.), p.tie(rail[k], b, 150.);
            for (int k = 0; k < 13; ++k) { const int s = p.add(V(-1.14 + k * .19, .50, .032), V(.036, .42, .010), Lom::Plank, white * (.94f + .06f * (k % 3)), 480.); p.tie(s, rail[0], 26.), p.tie(s, rail[1], 26.); }
        }
        {   // a round bale and what it is wound from
            auto& p = start("bale");
            int core = p.add(V(0., .62, 0.), V(.30, .58, .30), Lom::Straw, straw, 120., Lom::Drum, turnX(1.5708), 21.);
            p.tie(core, -1, 60.);
            for (int k = 0; k < 7; ++k) { const double a = k * .8976; p.tie(p.add(V(cos(a) * .43, .62 + sin(a) * .43, 0.), V(.225, .265, .60), Lom::Straw, straw * (.92f + .05f * (k % 3)), 115., Lom::Drum, turnZ(a) * turnX(1.5708), 14.), core, 340.); }
        }
        {
            auto& p = start("bales");
            const auto put = [&](double x, double y, double z, double yaw) { return p.add(V(x, y, z), V(.46, .20, .23), Lom::Straw, straw * float(.9 + .12 * (int(x * 7 + y * 13 + z * 3) & 1)), 130., Lom::Box, turnY(yaw), 20.); };
            vector<int> low_, mid;
            for (int i = 0; i < 4; ++i) for (int k : {0, 1}) { const int b = put((i - 1.5) * .95, .20, k * .48 - .24, .02 * (i - k)); p.tie(b, -1, 30.), low_.push_back(b); }
            for (int i = 0; i < 3; ++i) for (int k : {0, 1}) { const int b = put((i - 1.) * .95, .61, k * .48 - .24, -.03 * (i + k)); p.tie(b, low_[i * 2 + k], 24.), p.tie(b, low_[i * 2 + 2 + k], 24.), mid.push_back(b); }
            for (int i = 0; i < 2; ++i) { const int b = put((i - .5) * .97, 1.02, 0., .05); p.tie(b, mid[i * 2], 20.), p.tie(b, mid[i * 2 + 1], 20.); }
        }
        const auto barrel = [&](P& p, V at, int on, C3 c, double size = 1.) {
            const int body = p.add(at + V(0., .42 * size, 0.), V(.285, .42, .285) * size, Lom::Plank, c, 330., Lom::Drum, Q(1, 0, 0, 0), 12.);
            if (on < 0) p.tie(body, -1, 40.); else p.tie(body, on, 40.);
            for (double y : {.14, .70}) p.tie(p.add(at + V(0., y * size, 0.), V(.293, .022, .293) * size, Lom::Iron, iron, 900., Lom::Drum), body, 60.);
            return body;
        };
        { auto& p = start("barrel"); barrel(p, V(0.), -1, bare); }
        {
            auto& p = start("barrels");
            const int a = barrel(p, V(-.31, 0., 0.), -1, bare), b = barrel(p, V(.31, 0., .04), -1, bare * .9f);
            barrel(p, V(0., 0., .56), -1, bare * 1.05f), barrel(p, V(0., .85, .10), a, bare * .95f), (void)b;
        }
        { auto& p = start("crates"); crate(p, V(0.), 0., 0), crate(p, V(.62, 0., .05), .1, 1), crate(p, V(.28, .27, .02), -.06, 2); }
        {   // the fruit stall every coast road has
            auto& p = start("stall");
            vector<int> pole;
            for (double x : {-1.35, 1.35}) for (double z : {-.8, .8}) { const int k = p.add(V(x, 1.10, z), V(.030, 1.14, .030), Lom::Plank, white * .9f, 560.); p.tie(k, -1, 120.), pole.push_back(k); }
            const int top = p.add(V(0., .82, .15), V(1.40, .022, .52), Lom::Plank, bare, 520.);
            for (int k : pole) p.tie(top, k, 90.);
            const int front = p.add(V(0., .46, .66), V(1.38, .32, .014), Lom::Plank, sea * 1.3f, 500.);
            p.tie(front, top, 60.);
            for (int k = 0; k < 4; ++k) crate(p, V(-.98 + k * .65, .85, .16), 0., k, top);
            for (int k = 0; k < 7; ++k) { const int s = p.add(V(-1.29 + k * .43, 2.26, 0.), V(.214, .010, 1.02), Lom::Cloth, k % 2 ? white : red, 260., Lom::Box, turnX(.16)); p.tie(s, pole[k < 4 ? 0 : 2], 24.), p.tie(s, pole[k < 4 ? 1 : 3], 24.); }
        }
        {   // painted hives on a beam, as bee-keepers put them out by the lavender
            auto& p = start("hives");
            static const C3 paint[]{sea, sun, white, red * .8f, green * 2.f, sea * 1.5f};
            const int beam[2]{p.add(V(0., .16, -.17), V(1.75, .06, .05), Lom::Log, grey, 600.), p.add(V(0., .16, .17), V(1.75, .06, .05), Lom::Log, grey, 600.)};
            p.tie(beam[0], -1, 90.), p.tie(beam[1], -1, 90.);
            for (int k = 0; k < 6; ++k) {
                const int box = p.add(V(-1.42 + k * .57, .46, 0.), V(.22, .24, .24), Lom::Paint, paint[k], 260., Lom::Box, turnY(.02 * (k % 3 - 1)), 13.), lid = p.add(V(-1.42 + k * .57, .73, 0.), V(.25, .030, .27), Lom::Iron, iron * 1.3f, 500.);
                p.tie(box, beam[0], 50.), p.tie(box, beam[1], 50.), p.tie(lid, box, 14.);
            }
        }
        {
            auto& p = start("woodpile");
            const int a = p.add(V(-1.12, .48, 0.), V(.045, .58, .045), Lom::Log, dark, 640.), b = p.add(V(1.12, .48, 0.), V(.045, .58, .045), Lom::Log, dark, 640.);
            p.tie(a, -1, 260.), p.tie(b, -1, 260.);
            for (int row = 0; row < 5; ++row) for (int k = 0; k < 11 - row % 2; ++k) {
                const double r = .088 + .012 * ((row * 5 + k * 3) % 4) / 3.;
                const int l = p.add(V(-.97 + (k + .5 * (row % 2)) * .194, .10 + row * .172, .02 * ((row + k) % 3 - 1)), V(r, .27, r), Lom::Log, bare * (.8f + .1f * ((row + k * 2) % 4)), 620., Lom::Drum, turnX(1.5708));
                p.tie(l, -1, 7. + 2. * row);
            }
        }
        {
            auto& p=start("pergola");
            int rail[2];
            for (int j=0;j<2;++j) {
                const double z=j ? 1.55 : -1.55;
                rail[j]=p.add(V(0,2.40,z),V(2.30,.067,.071),Lom::Plank,bare*.74f,530.);
                for (double x:{-2.10,2.10}) {
                    int post=p.add(V(x,1.14,z),V(.068,1.26,.068),Lom::Log,bare*.69f,580.);
                    p.tie(post,-1,630.);
                    p.tie(rail[j],post,320.);
                    int brace=p.add(V(x*.88,2.16,z),V(.36,.036,.033),Lom::Plank,bare*.67f,530.,Lom::Box,turnZ(x<0?.78:-.78));
                    p.tie(brace,post,65.); p.tie(brace,rail[j],55.);
                }
            }
            for (int i=0;i<9;i++) {
                double x=(i-4)*.52;
                int slat=p.add(V(x,2.51,0),V(.044,.043,1.86),Lom::Plank,bare*.83f,515.);
                for (int j:rail) p.tie(slat,j,74.);
                for (int k=0;k<6;++k) {
                    double a=i*31.72+k*51.43;
                    V at(x+.13*sin(a),2.61+.105*cos(a),.64*(k-2.5));
                    const int bud=p.add(at,V(.31+.08*cos(a),.087+.038*sin(a),.41),Lom::Crown,green*float(.53+.18*sin(a)),22.,Lom::Ball,turnY(a)*turnZ(.32*cos(a)));
                    p.tie(bud,slat,3.);
                    if ((k==5 || k==0) && cos(a)<.74) {
                        int vine=p.add(at+V(.08,-.26,k?.11:-.11),V(.18,.22+.17*cos(a),.098),Lom::Crown,green*.51f,17.,Lom::Ball,turnZ(.52*sin(a)));
                        p.tie(vine,bud,2.);
                        if(i%3) p.tie(p.add(at+V(0,-.43,0),V(.074,.115,.074),Lom::Fruit,C3(.27f,.13f,.25f),260.,Lom::Ball),vine,1.4);
                    }
                }
            }
        }
        {
            auto& p=start("garden");
            int top=p.add(V(0.,.73,0.),V(.49,.028,.49),Lom::Plank,bare*.84f,530.);
            for(double x:{-.39,.39})for(double z:{-.39,.39}) {
                int foot=p.add(V(x,.35,z),V(.035,.35,.035),Lom::Plank,bare*.71f,520.);
                p.tie(foot,top,42.);
                p.tie(foot,-1,5.);
            }
            for(int i=0;i<4;i++) chair(p,V(.83*cos(i*pi*.5),0.,.83*sin(i*pi*.5)),pi-i*pi*.5,sea);
            p.tie(p.add(V(.15,.884,.10),V(.092,.13,.092),Lom::Clay,clay,530.,Lom::Drum),top,4.);
        }
        {
            auto& p = start("cafe");
            const int foot = p.add(V(0., .02, 0.), V(.21, .02, .21), Lom::Iron, iron, 2400., Lom::Drum), stem = p.add(V(0., .37, 0.), V(.025, .35, .025), Lom::Iron, iron, 2400., Lom::Drum), top = p.add(V(0., .73, 0.), V(.36, .014, .36), Lom::Plank, white, 700., Lom::Drum);
            p.tie(foot, -1, 20.), p.tie(stem, foot, 60.), p.tie(top, stem, 45.);
            for (int k = 0; k < 2; ++k) p.tie(p.add(V(.12 * (k ? 1 : -1), .80, .08), V(.034, .060, .034), Lom::Glass, C3(.9f, 1.f, .95f), 900., Lom::Drum, Q(1, 0, 0, 0), 2.2), top, 1.5);
            chair(p, V(.72, 0., .05), pi + .1, bare), chair(p, V(-.70, 0., .12), -.15, bare), chair(p, V(.02, 0., -.74), 1.5, bare);
            const int pole = p.add(V(.0, 1.30, .62), V(.022, 1.30, .022), Lom::Plank, white, 560., Lom::Drum);
            p.tie(pole, -1, 45.);
            for (int k = 0; k < 8; ++k) { const double a = k * .7854; p.tie(p.add(V(cos(a) * .58, 2.36, .62 + sin(a) * .58), V(.62, .008, .235), Lom::Cloth, k % 2 ? white : sea * 1.2f, 220., Lom::Box, turnY(-a) * turnZ(-.26)), pole, 9.); }
        }
        {
            auto& p = start("pot");
            const int pot = p.add(V(0., .22, 0.), V(.21, .22, .21), Lom::Clay, clay, 900., Lom::Drum, Q(1, 0, 0, 0), 3.2), rim = p.add(V(0., .43, 0.), V(.235, .030, .235), Lom::Clay, clay * 1.05f, 900., Lom::Drum, Q(1, 0, 0, 0), 3.2);
            p.tie(pot, -1, 14.), p.tie(rim, pot, 16.);
            for (int k = 0; k < 9; ++k) { const double a = k * 2.4, r = .06 + .018 * k; p.tie(p.add(V(cos(a) * r, .58 + .035 * (k % 4), sin(a) * r), V(.13, .11, .13), Lom::Leaf, green * (.8f + .1f * (k % 4)), 60., Lom::Ball), pot, 3.); }
            for (int k = 0; k < 7; ++k) { const double a = k * 1.9 + .4; p.tie(p.add(V(cos(a) * .19, .66 + .04 * (k % 3), sin(a) * .19), V(.045), Lom::Fruit, k % 2 ? C3(1.5f, .10f, .30f) : C3(1.5f, .22f, .42f), 60., Lom::Ball), pot, 1.); }
        }
        {
            auto& p = start("bench");
            int leg[2];
            for (int k : {0, 1}) leg[k] = p.add(V(k ? .62 : -.62, .22, 0.), V(.05, .22, .20), Lom::Block, C3(1.1f), 2200.), p.tie(leg[k], -1, 190.);
            for (int k = 0; k < 3; ++k) { const int s = p.add(V(0., .46, -.13 + k * .13), V(.82, .020, .055), Lom::Plank, bare, 560.); p.tie(s, leg[0], 55.), p.tie(s, leg[1], 55.); }
            for (int k = 0; k < 2; ++k) { const int s = p.add(V(0., .64 + k * .15, -.23), V(.82, .055, .016), Lom::Plank, bare, 560., Lom::Box, turnX(-.16)); p.tie(s, leg[0], 45.), p.tie(s, leg[1], 45.); }
        }
        {
            auto& p = start("bin");
            const int b = p.add(V(0., .42, 0.), V(.22, .40, .22), Lom::Paint, green * 1.1f, 190., Lom::Drum), l = p.add(V(0., .85, 0.), V(.235, .035, .235), Lom::Paint, green * .8f, 190., Lom::Drum);
            p.tie(b, -1, 40.), p.tie(l, b, 9.);
        }
        {   // pots for the lobsters, drying on the quay
            auto& p = start("traps");
            for (int k = 0; k < 7; ++k) { const int row = k < 4 ? 0 : k < 6 ? 1 : 2, i = k - (row == 0 ? 0 : row == 1 ? 4 : 6); const int b = p.add(V((i - (3 - row) * .5) * .66, .20 + row * .37, .03 * (k % 3)), V(.30, .175, .22), Lom::Cloth, C3(.30f, .34f, .30f) * (1.f + .15f * (k % 3)), 60., Lom::Box, turnY(.04 * (k % 3 - 1))); p.tie(b, -1, 9.); }
            for (int k = 0; k < 4; ++k) p.tie(p.add(V(-1.1 + k * .7, .10, .42), V(.10), Lom::Rubber, k % 2 ? sun : red, 120., Lom::Ball), -1, 2.);
        }
        {   // a small wooden boat laid up on two trestles
            auto& p = start("boat");
            int rest[2];
            for (int k : {0, 1}) rest[k] = p.add(V(k ? 1.0 : -1.0, .22, 0.), V(.06, .22, .62), Lom::Log, dark, 640.), p.tie(rest[k], -1, 160.);
            const int keel = p.add(V(0., .50, 0.), V(1.75, .06, .05), Lom::Plank, C3(.9f, .85f, .8f), 650.);
            p.tie(keel, rest[0], 120.), p.tie(keel, rest[1], 120.);
            for (double s : {-1., 1.}) {
                int below = keel;
                for (int k = 0; k < 4; ++k) {
                    const double out = .16 + .17 * k, y = .55 + .115 * k + .02 * k * k;
                    const int mid = p.add(V(-.18, y, s * out), V(1.12, .085, .016), Lom::Paint, k == 3 ? sea * 1.2f : white, 560., Lom::Box, turnX(s * (1.05 - .24 * k)));
                    p.tie(mid, below, 130.);
                    const int bow = p.add(V(1.32, y + .03, s * out * .52), V(.48, .080, .015), Lom::Paint, k == 3 ? sea * 1.2f : white, 560., Lom::Box, turnY(s * (.12 + .27 * k)) * turnX(s * (.9 - .2 * k)));
                    p.tie(bow, mid, 90.), below = mid;
                }
                p.tie(p.add(V(-1.30, .78, s * .26), V(.016, .26, .26), Lom::Paint, white, 560.), keel, 70.);
            }
            for (double x : {-.7, .3}) p.tie(p.add(V(x, .88, 0.), V(.11, .018, .60), Lom::Plank, bare, 560.), keel, 60.);
        }
        {
            auto& p = start("cone");
            const int b = p.add(V(0., .02, 0.), V(.19, .02, .19), Lom::Rubber, C3(.1f), 700.);
            p.tie(b, -1, 2.);
            for (int k = 0; k < 4; ++k) p.tie(p.add(V(0., .11 + .15 * k, 0.), V(.125 - .028 * k, .076, .125 - .028 * k), Lom::Rubber, k % 2 ? white : C3(1.7f, .30f, .04f), 260., Lom::Drum), b, 90.);
        }
        {   // the water-filled barrier of a race
            auto& p = start("barrier");
            const int a = p.add(V(0., .20, 0.), V(.74, .20, .22), Lom::Rubber, red, 150.), b = p.add(V(0., .62, 0.), V(.74, .22, .11), Lom::Rubber, white, 120.);
            p.tie(a, -1, 90.), p.tie(b, a, 700.);
        }
        {
            auto& p = start("tyres");
            for (int k = 0; k < 3; ++k) { int below = -1; for (int j = 0; j < 4; ++j) { const int t = p.add(V((k - 1) * .63, .10 + j * .20, 0.), V(.31, .098, .31), Lom::Rubber, j == 3 ? white * .8f : C3(.07f), 260., Lom::Drum); p.tie(t, below, below < 0 ? 26. : 16.), below = t; } }
        }
        {
            auto& p = start("banner");
            const int a = p.add(V(-1.4, .85, 0.), V(.028, .92, .028), Lom::Iron, iron, 700., Lom::Drum), b = p.add(V(1.4, .85, 0.), V(.028, .92, .028), Lom::Iron, iron, 700., Lom::Drum);
            p.tie(a, -1, 130.), p.tie(b, -1, 130.);
            for (int k = 0; k < 6; ++k) { const int c = p.add(V(-1.165 + k * .466, .92, 0.), V(.235, .42, .008), Lom::Cloth, k % 3 == 0 ? sea * 1.4f : k % 3 == 1 ? white : C3(1.5f, .42f, .20f), 200.); p.tie(c, k < 3 ? a : b, 30.); }
        }
        {   // a cart with two wheels, left where the work ended
            auto& p = start("cart");
            const int bed = p.add(V(0., .66, 0.), V(1.05, .03, .52), Lom::Plank, bare * .9f, 560.), axle = p.add(V(0., .46, 0.), V(.05, .05, .70), Lom::Log, dark, 700.);
            p.tie(bed, axle, 240.);
            for (double s : {-1., 1.}) {
                const int hub = p.add(V(0., .46, s * .74), V(.09, .05, .09), Lom::Log, dark, 700., Lom::Drum, turnX(1.5708));
                p.tie(hub, axle, 160.);
                for (int k = 0; k < 6; ++k) p.tie(p.add(V(0., .46, s * .74), V(.44, .030, .018), Lom::Plank, dark * 1.2f, 600., Lom::Box, turnZ(k * .5236)), hub, 80.);
                for (int k = 0; k < 10; ++k) { const double a = k * .6283; const int r = p.add(V(cos(a) * .44, .46 + sin(a) * .44, s * .74), V(.030, .145, .030), Lom::Plank, dark, 640., Lom::Box, turnZ(a)); p.tie(r, hub, 70.); if (k == 7 || k == 8) p.tie(r, -1, 30.); }
                p.tie(p.add(V(0., .84, s * .50), V(1.05, .15, .016), Lom::Plank, bare * .85f, 540.), bed, 70.);
                p.tie(p.add(V(1.75, .62, s * .30), V(.80, .032, .032), Lom::Log, dark, 640., Lom::Box, turnZ(-.10)), bed, 90.);
            }
            const int stand = p.add(V(.95, .32, 0.), V(.035, .32, .035), Lom::Log, dark, 640.);
            p.tie(stand, bed, 90.), p.tie(stand, -1, 40.);
        }
        {
            auto& p = start("guide"); // where the footpaths go
            const int post = p.add(V(0., 1.05, 0.), V(.055, 1.15, .055), Lom::Log, bare, 620.);
            p.tie(post, -1, 520.);
            for (int k = 0; k < 3; ++k) p.tie(p.add(V((k % 2 ? -1. : 1.) * .30, 1.98 - k * .21, .06), V(.36, .075, .012), Lom::Plank, k == 1 ? sun : bare * 1.15f, 520., Lom::Box, turnY(.3 * (k - 1))), post, 40.);
        }
        {
            auto& p = start("trough");
            for (double s : {-1., 1.}) p.tie(p.add(V(0., .26, s * .27), V(.80, .24, .05), Lom::Block, C3(1.05f), 2300.), -1, 900.), p.tie(p.add(V(s * .80, .26, 0.), V(.05, .24, .27), Lom::Block, C3(1.05f), 2300.), -1, 900.);
        }
        // ---- what the map shows itself until it is struck
        {
            auto& p = start("post");
            const int a = p.add(V(0., .10, 0.), V(.055, .52, .045), Lom::Paint, white, 420.), b = p.add(V(0., .32, 0.), V(.062, .10, .052), Lom::Paint, C3(.06f), 420.);
            p.tie(a, -1, 60.), p.tie(b, a, 90.);
            p.tie(p.add(V(0., .32, .05), V(.050, .045, .006), Lom::Paint, red, 420.), b, 20.);
        }
        {
            auto& p = start("arrow");
            const int a = p.add(V(0., -.10, -.05), V(.034, .95, .034), Lom::Iron, iron, 700.);
            const int b = p.add(V(0., .23, 0.), V(.36, .36, .010), Lom::Paint, white, 900.);
            p.tie(a, -1, 260.), p.tie(b, a, 90.);
            for (double x : {-.17, .10}) for (double s : {-1., 1.}) p.tie(p.add(V(x + .02, .23 + s * .14, .014), V(.075, .17, .004), Lom::Paint, red, 300., Lom::Box, turnZ(s * .52)), b, 60.);
        }
        {
            auto& p = start("board");
            const int a = p.add(V(-.48, -.02, 0.), V(.034, 1.30, .034), Lom::Iron, iron, 700., Lom::Drum), b = p.add(V(.48, -.02, 0.), V(.034, 1.30, .034), Lom::Iron, iron, 700., Lom::Drum);
            const int s = p.add(V(0., .93, .03), V(.75, .28, .014), Lom::Paint, C3(1.62f, 1.20f, .02f), 900.);
            p.tie(a, -1, 330.), p.tie(b, -1, 330.), p.tie(s, a, 120.), p.tie(s, b, 120.);
        }
        {
            auto& p = start("lamp");
            const int a = p.add(V(0., -.55, 0.), V(.07, 2.05, .07), Lom::Paint, C3(.16f, .18f, .18f), 700., Lom::Drum), b = p.add(V(0., 1.95, 0.), V(.050, .62, .050), Lom::Paint, C3(.16f, .18f, .18f), 700., Lom::Drum), c = p.add(V(0., 2.55, .55), V(.036, .036, .58), Lom::Paint, C3(.16f, .18f, .18f), 700.);
            p.tie(a, -1, 1900.), p.tie(b, a, 700.), p.tie(c, b, 260.), p.tie(p.add(V(0., 2.48, 1.08), V(.13, .06, .24), Lom::Glass, C3(1.6f), 500., Lom::Box, Q(1, 0, 0, 0), 4.), c, 60.);
        }
        {
            auto& p = start("wall");
            p.tie(p.add(V(0.), V(1.5, .5, .32), Lom::Dry, C3(1.f), 1600.), -1, 2600.);
        }
        for (auto& [n, p] : all) p.close();
    }
};
unsigned hashOf(int a, int b, int c) {
    unsigned n = unsigned(a) * 374761393u + unsigned(b) * 668265263u + unsigned(c) * 2246822519u;
    n = (n ^ (n >> 13)) * 1274126177u;
    return n ^ (n >> 16);
}
} // namespace
const Lom::Plan& Lom::plan(const string& name) {
    static const Builder b;
    return b.all.at(name);
}
// Protect the mapped street furniture and pedestrian stops from additional
// breakable props. Test the rotated bounds, including off-centre stacks.
namespace { constexpr double frontCell = 8.; }
bool Lom::obstructs(const Plan& p, V at, double yaw) const {
    if (fronts.empty()) return false;
    const double c = cos(yaw), s = sin(yaw);
    const double r = hypot(max(abs(p.low.x), abs(p.high.x)), max(abs(p.low.z), abs(p.high.z))) + 1.;
    const int i0 = int(floor((at.x - r) / frontCell)), i1 = int(floor((at.x + r) / frontCell));
    const int j0 = int(floor((at.z - r) / frontCell)), j1 = int(floor((at.z + r) / frontCell));
    for (int j = j0; j <= j1; ++j) for (int i = i0; i <= i1; ++i) {
        const auto it = fronts.find(keyOf(i, j));
        if (it == fronts.end()) continue;
        for (const auto& f : it->second) {
            const V d = f.at - at;
            if (d.y > p.high.y + .35 || d.y + 2. < p.low.y) continue;
            const double x = c * d.x - s * d.z, z = s * d.x + c * d.z;
            const double dx = x - clamp(x, p.low.x, p.high.x), dz = z - clamp(z, p.low.z, p.high.z);
            if (dx * dx + dz * dz < f.radius * f.radius) return true;
        }
    }
    return false;
}
// The scenes beside the roads, each where its trade is at home. Counted once for the whole country.
void Lom::along() {
    laid = true;
    const auto& wild = road.world.wild;
    if (!wild.gives || !wild.ground) return;
    for (const auto& g:wild.gardens)
        beside[keyOf(int(floor(g.at.x/cell)),int(floor(g.at.z/cell)))].push_back({&plan(g.name),g.at,g.yaw});
    for (int i=0;i<int(wild.hedges.size());++i) {
        const auto& h=wild.hedges[i];
        Prop p{&plan("hedge"),h.at,h.yaw};
        p.hedge=i;
        beside[keyOf(int(floor(h.at.x/cell)),int(floor(h.at.z/cell)))].push_back(p);
    }
    const auto reserveFront = [&](V at, double radius) {
        fronts[keyOf(int(floor(at.x / frontCell)), int(floor(at.z / frontCell)))].push_back({at, radius});
    };
    for (const auto& e : wild.errands) {
        const int kind = int(e.kind);
        if (kind < 0 || kind > 4) continue;
        const V at(e.x, e.y, e.z);
        reserveFront(at, kind == 2 ? .47 : kind == 0 ? .85 : .68);
        // In terraces.py seats are .53 or .59 metres from the table centre.
        if (kind == 2) reserveFront(at + .56 * V(cos(e.face), 0., -sin(e.face)), .59);
    }
    const auto grows = [&](double x, double z, int k) {
        const int i = int((x - wild.ground.x0) / 4.), j = int((z - wild.ground.z0) / 4.);
        return i < 0 || j < 0 || i >= wild.soilW || j >= wild.soilH ? 0 : int(wild.gives[4 * (size_t(j) * wild.soilW + i) + k]);
    };
    const auto put = [&](const char* name, V at, double yaw, float tone) {
        const auto& p = plan(name);
        if (!obstructs(p, at, yaw)) beside[keyOf(int(floor(at.x / cell)), int(floor(at.z / cell)))].push_back({&p, at, yaw, tone});
    };
    for (int w = 0; w < int(road.ways.size()); ++w) {
        const auto& way = road.ways[w];
        if (way.kind <= Road::Expressway) continue;
        for (double s = way.base + 30.; s < way.end() - 30.;) {
            const int step = int((s - way.base) / 4.);
            auto rnd = [&, n = 0]() mutable { return (hashOf(w, step, ++n) & 0xffff) / 65536.; };
            const double gap = 15. + 44. * rnd() * rnd() + 8. * rnd();
            const double pick = rnd(), side = rnd() < .5 ? -1. : 1., tone = .82 + .34 * rnd();
            const auto a = road.at(s);
            // A spot at the side: metres out from the edge and along; false where it is steep, wet, built over or another road.
            const auto spot = [&](double along_, double out, V& at, double& yaw, double steep = .22) {
                const auto q = road.at(clamp(s + along_, way.base, way.end()));
                const double u = side * (q.hw + out);
                at = V(q.x - q.hz * u, 0., q.z + q.hx * u), yaw = -atan2(q.hz, q.hx);
                if (road.bridge(s + along_) || road.tunnel(s + along_, 2.) > 0.) return false;
                at.y = road.world.height(at.x, at.z);
                if ((grows(at.x, at.z, 2) & 15) == 7) return false; // the yards of stations and works are kept clear
                if (abs(at.y - q.y) > 1.1 + out * .16 || at.y < 1.) return false;
                const double dx = road.world.height(at.x + 1.2, at.z) - road.world.height(at.x - 1.2, at.z), dz = road.world.height(at.x, at.z + 1.2) - road.world.height(at.x, at.z - 1.2);
                if (hypot(dx, dz) / 2.4 > steep || wild.mire(at.x, at.z) > .06 || wild.water(at.x, at.z) > at.y - .2) return false;
                const auto n = road.nearest(at.x, at.z, at.y);
                if (n.d < road.at(n.s).hw + min(out, .9) - .1) return false;
                for (int j = -1; j <= 1; ++j) for (int i = -1; i <= 1; ++i)
                    if (const auto it = road.world.blocks.find(int(floor((at.x - wild.ground.x0) / WildSurvey::cell)) + i + 4096 * (int(floor((at.z - wild.ground.z0) / WildSurvey::cell)) + j)); it != road.world.blocks.end())
                        for (int k : it->second) {
                            const auto& b = wild.boxes[k];
                            const double cx = at.x - b.x, cz = at.z - b.z, c = cos(b.yaw), t = sin(b.yaw);
                            if (abs(c * cx - t * cz) < b.hx + .75 && abs(t * cx + c * cz) < b.hz + .75) return false;
                        }
                return true;
            };
            V at;
            double yaw;
            // The nearest field on this side, up to forty metres off.
            int crop = 0, trees = 0;
            double field = 9.;
            for (double out : {9., 18., 28., 40.}) {
                const V look(a.x - a.hz * side * (a.hw + out), 0., a.z + a.hx * side * (a.hw + out));
                if (out < 10.) trees = grows(look.x, look.z, 3);
                if ((crop = grows(look.x, look.z, 2) & 15)) { field = out; if (crop == 7) crop = 0; break; }
            }
            const V edge(a.x - a.hz * side * (a.hw + 2.), 0., a.z + a.hx * side * (a.hw + 2.));
            const bool town = grows(edge.x, edge.z, 2) >> 4;
            if (town) {
                static const char* street[]{"cafe", "pot", "bench", "bin", "crates", "barrel", "pot", "cafe", "pot", "stall"};
                const char* name = street[int(pick * 9.99)];
                const double out = string(name) == "cafe" || string(name) == "stall" ? 2.0 : 1.0;
                if (spot(0., out, at, yaw)) put(name, at, yaw + (side > 0. ? 0. : pi), float(tone));
                if (string(name) == "pot") for (double d : {1.4, 2.8}) if (spot(d, out, at, yaw)) put(name, at, yaw + d, float(tone));
                if (string(name) == "cafe" && spot(2.6, out, at, yaw)) put(name, at, yaw + 1.1, float(tone));
                s += gap * .55;
                continue;
            }
            if (crop && crop != 2 && pick < .80) {
                // A field: its fence along the road, bales on the stubble, hives by the lavender.
                if (pick < .30) {
                    const char* name = pick < .22 ? "fence" : "picket";
                    const double bay = pick < .22 ? 3. : 2.4;
                    const int bays = 5 + int(rnd() * 14.);
                    for (int k = 0; k < bays; ++k) {
                        V next;
                        double ignore;
                        if (!spot(k * bay, 2.6, at, yaw, .34) || !spot(k * bay + bay, 2.6, next, ignore, .34)) continue;
                        const V mid = .5 * (at + next);
                        if (length(next - at) > bay * 1.12 || abs(next.y - at.y) > .5) continue;
                        put(name, V(mid.x, .5 * (at.y + next.y), mid.z), -atan2(next.z - at.z, next.x - at.x), float(tone));
                    }
                    s += bays * bay;
                } else if (crop == 1 || crop == 6) {
                    const int n = 2 + int(rnd() * 5.);
                    for (int k = 0; k < n; ++k)
                        if (spot(-14. + 34. * rnd(), field + 26. * rnd(), at, yaw, .20)) put(k % 4 == 3 ? "bales" : "bale", at, rnd() * 6.28, float(tone));
                } else if (crop == 5 || crop == 4) {
                    if (spot(0., 4.2, at, yaw, .24)) put(crop == 5 ? "hives" : pick < .52 ? "crates" : "cart", at, yaw + pi * (side > 0.), float(tone));
                } else if (crop == 3 && spot(0., 3.6, at, yaw, .16)) put(pick < .48 ? "barrels" : "cart", at, yaw + rnd(), float(tone));
            } else if ((way.kind == Road::Coastal || way.kind == Road::Country) && pick < (way.kind == Road::Coastal ? .20 : .06)) {
                if (spot(0., 3.4, at, yaw, .16)) {
                    put("stall", at, yaw + (side > 0. ? pi : 0.), float(tone));
                    if (spot(3.2, 3.2, at, yaw, .2)) put("crates", at, yaw + .3, float(tone));
                    if (spot(-2.8, 3.0, at, yaw, .2)) put("barrel", at, yaw, float(tone));
                }
            } else if (trees > 70 && pick < .62) {
                if (spot(0., 2.6 + rnd(), at, yaw, .24)) put(pick < .38 ? "woodpile" : "guide", at, yaw + .12 * (rnd() - .5), float(tone));
            } else if (pick < .26 && trees < 60) {
                if (spot(0., 3.2, at, yaw, .18)) put(array{"trough", "cart", "guide", "hives", "hives"}[int(rnd() * 4.99)], at, yaw + .2 * (rnd() - .5), float(tone));
            } else if (pick > .86 && trees < 90) {
                const int bays = 4 + int(rnd() * 9.);
                for (int k = 0; k < bays; ++k) {
                    V next;
                    double ignore;
                    if (!spot(k * 3., 3., at, yaw, .30) || !spot(k * 3. + 3., 3., next, ignore, .30) || abs(next.y - at.y) > .55 || length(next - at) > 3.4) continue;
                    put("fence", V(.5 * (at + next)), -atan2(next.z - at.z, next.x - at.x), float(tone));
                }
                s += bays * 3.;
            }
            s += gap;
        }
    }
    // Quays: boats laid up, traps and barrels near the water of the towns.
}
vector<pair<V, double>> Lom::find(const string& name) {
    if (!laid) along();
    vector<pair<V, double>> out;
    static const map<string, int> baked{{"post", 1}, {"arrow", 2}, {"board", 3}, {"lamp", 4}, {"wall", 5}};
    if (const auto it = baked.find(name); it != baked.end()) {
        for (const auto& [k, kind] : road.world.wild.weak)
            if (kind == it->second) { const auto& b = road.world.wild.boxes[k]; out.emplace_back(V(b.x, b.y - b.hy, b.z), b.yaw); }
    } else
        for (const auto& [key, list] : beside) for (const auto& p : list) if (p.plan->name == name) out.emplace_back(p.at, p.yaw);
    sort(out.begin(), out.end(), [](const auto& a, const auto& b) { return a.first.x < b.first.x; });
    return out;
}
const vector<Lom::Prop>* Lom::around(int i, int j) {
    const auto k = keyOf(i, j);
    if (const auto it = cells.find(k); it != cells.end()) return &it->second;
    if (Road::proving) return nullptr;
    if (!laid) along();
    auto& list = cells[k];
    grow(i, j, list);
    return &list;
}
void Lom::grow(int i, int j, vector<Prop>& out) {
    if (const auto it = beside.find(keyOf(i, j)); it != beside.end()) out = it->second;
    const auto& wild = road.world.wild;
    if (!wild.ground) return;
    const double x0 = i * cell, z0 = j * cell;
    const int a0 = int(floor((x0 - wild.ground.x0) / WildSurvey::cell)), a1 = int(floor((x0 + cell - wild.ground.x0) / WildSurvey::cell)), b0 = int(floor((z0 - wild.ground.z0) / WildSurvey::cell)), b1 = int(floor((z0 + cell - wild.ground.z0) / WildSurvey::cell));
    static deque<Plan> walls;
    for (int b = b0; b <= b1; ++b) for (int a = a0; a <= a1; ++a) {
        const auto it = road.world.blocks.find(a + 4096 * b);
        if (it == road.world.blocks.end()) continue;
        for (int k : it->second) {
            const auto& box = wild.boxes[k];
            if (box.x < x0 || box.x >= x0 + cell || box.z < z0 || box.z >= z0 + cell) continue;
            const int weak = wild.weakness(k);
            if (weak >= 1 && weak <= 4) {
                static const char* names[]{"", "post", "arrow", "board", "lamp"};
                Prop p{&plan(names[weak]), V(box.x, box.y, box.z), box.yaw};
                p.box = k, out.push_back(p);
            } else if (weak == 5) {
                auto& w = walls.emplace_back(plan("wall"));
                w.parts[0].half = V(box.hx, box.hy, box.hz), w.close();
                Prop p{&w, V(box.x, box.y, box.z), box.yaw};
                p.box = k, out.push_back(p);
            } else if (!weak && box.hy > 2.2 && box.hx > 2.6 && box.hz > 2.6 && box.hx < 12.) {
                // A house has something at its walls.
                const unsigned h = hashOf(k, 17, 5);
                static const char* yard[]{"woodpile", "pot", "barrel", "bench", "pot", "crates", "pot", "barrels", "traps", "boat"};
                for (int side = 0; side < 4; ++side) {
                    const unsigned q = hashOf(k, side, 11);
                    if (q % 100 > 42) continue;
                    const int what = int(q / 128 % 10);
                    const bool quay = box.y - box.hy < 5.;
                    if (what >= 8 && !quay) continue;
                    const double wide = side % 2 ? box.hz : box.hx, deep = side % 2 ? box.hx : box.hz, along_ = ((h >> side * 4 & 15) / 15. - .5) * max(0., wide * 2. - 3.2), off = what == 9 ? 1.6 : what == 0 ? .50 : .55;
                    const double turn = box.yaw + side * pi * .5;
                    const V x(cos(turn), 0., -sin(turn)), z(sin(turn), 0., cos(turn));
                    V at = V(box.x, 0., box.z) + z * (deep + off) + x * along_;
                    at.y = road.world.height(at.x, at.z);
                    if (at.y < .8 || at.y < box.y - box.hy - .4 || at.y > box.y) continue;
                    if (const int gi = int((at.x - wild.ground.x0) / 4.), gj = int((at.z - wild.ground.z0) / 4.); wild.gives && gi >= 0 && gj >= 0 && gi < wild.soilW && gj < wild.soilH && (wild.gives[4 * (size_t(gj) * wild.soilW + gi) + 2] & 15) == 7) continue;
                    const double slope = hypot(road.world.height(at.x + 1., at.z) - road.world.height(at.x - 1., at.z), road.world.height(at.x, at.z + 1.) - road.world.height(at.x, at.z - 1.)) * .5;
                    const auto n = road.nearest(at.x, at.z, at.y);
                    if (slope > .16 || n.d < road.at(n.s).hw + 1.1) continue;
                    bool taken = false;
                    for (int c = -1; c <= 1 && !taken; ++c) for (int d = -1; d <= 1 && !taken; ++d)
                        if (const auto o = road.world.blocks.find(int(floor((at.x - wild.ground.x0) / WildSurvey::cell)) + d + 4096 * (int(floor((at.z - wild.ground.z0) / WildSurvey::cell)) + c)); o != road.world.blocks.end())
                            for (int m : o->second) {
                                if (m == k) continue;
                                const auto& e = wild.boxes[m];
                                const double cx = at.x - e.x, cz = at.z - e.z, p = cos(e.yaw), t = sin(e.yaw);
                                if (abs(p * cx - t * cz) < e.hx + 1.2 && abs(t * cx + p * cz) < e.hz + 1.2) { taken = true; break; }
                            }
                    if (!taken && !obstructs(plan(yard[what]), at, turn)) out.push_back({&plan(yard[what]), at, turn, float(.82 + .34 * (h >> 20 & 15) / 15.)});
                }
            }
        }
    }
}
} // namespace coast
