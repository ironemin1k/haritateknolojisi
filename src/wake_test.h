#pragma once
#include "wake.h"
#include "wreck.h"

// Test the same fixed-time inputs sent to the water solver. A controlled
// depth/speed sweep complements the live runs, where the car decelerates.
static void checkWake(const Road& road) {
    for (double d : {.006, .035, .12, .24, .36}) {
        double low = -1.;
        cerr << "WATER depth " << d << " m:";
        for (double v : {0., 7., 10., 42., 80., 130.}) {
            const double speed = v / 3.6;
            const double value = Wake::spray(d,speed,speed,0.);
            require(value > low && value < 1. && (v > 0. || value == 0.), "Water response clipped or moving at rest");
            if (v > 0.) require(value > Wake::spray(d*.5,speed,speed,0.), "Water depth ignored");
            low = value;
            cerr << " " << v << "=" << value;
        }
        cerr << endl;
    }
    require(Wake::spray(0.,30.,30.,7.) == 0. && Wake::spray(.15,0.,0.,5.) > .2 &&
            Wake::spray(.15,0.,14.,0.) > .1, "Water landing or driven wheel");
    for (int hz : {30,60,120,144}) {
        Frame f{};
        f.live = true;
        auto& c = f.car;
        c.v = 12.;
        auto place = [&](double x) {
            c.pos = V(x,492.,-4824.);
            c.frame = trans(x,492.,-4824.);
        };
        place(-894.);
        auto& tyre = c.patch[1];
        tyre.water = .16;
        tyre.waterY = 492.16;
        tyre.mire = .73;
        tyre.spray = Wake::spray(tyre.water,12.,12.,0.);
        Wake w;
        int count = 0;
        for (int i=0; i<=hz; ++i) {
            f.t = double(i)/hz;
            // Isolate tyre motion from the actual bumper and bed in this test.
            place(-894.+12.*f.t);
            c.frame[3].y = 495.;
            f.cut = (i == hz/2);
            w.advance(f,road);
            count += int(w.steps.size());
            require(w.steps.size() <= Wake::limit && w.history.size() <= Wake::life, "Unbounded water history");
        }
        require(count == 121 && w.valid && w.sheets.size() == Wake::life-1, "Water depends on render rate");
        const auto tip = w.sheets.back();
        require(tip.phase.z == 1.f && tip.b.face.x == 0.f && tip.b.face.y > .99f &&
                abs(tip.b.point.x-tip.a.point.x-.1f) < .0002f, "Jet discontinuity at wheel");
        w.advance(f,road);
        require(w.steps.empty() && !w.sheets.empty(), "Paused water changed");
        c.v = -12.;
        auto reverse = Wake::contacts(f,road);
        require(reverse[1].flow.x < -.99f && reverse[1].face.y > .99f, "Reversing sends water in the wrong direction");
        f.wreck = make_shared<Wreck>();
        f.wreck->lost[1] = true;
        auto lost = Wake::contacts(f,road);
        require(lost[1].face.z == 0.f, "Detached wheel throwing water");
        c.v = 0.;
        tyre = {};
        const glm::vec2 lastOrigin(w.area);
        for (int i=1; i<=5*hz; ++i) {
            f.t = 1.+double(i)/hz;
            place(-882.+6.*(f.t-1.));
            w.advance(f,road);
            if (i == hz) require(w.valid && w.sheets.empty() && glm::vec2(w.area) == lastOrigin, "Moving an abandoned wake");
        }
        require(!w.valid && w.area.w == 0. && w.history.empty(), "Standing water never settles");
        cerr << "WATER " << hz << " Hz, " << count << " samples, no wake after 5 s" << endl;
    }
    Frame f{};
    f.live = true;
    f.car.v = 9.;
    f.car.pos = V(-893.,road.world.height(-893.,-4822.),-4822.);
    f.car.frame = glm::translate(M(1.),f.car.pos);
    const auto hit = Wake::contacts(f,road);
    require(hit[4].face.z > .01f || hit[5].face.z > .01f, "Bumper missed the F1 ford");
    Wake w;
    for (int k=0; k<8; ++k) {
        f.t = k/60.;
        w.advance(f,road);
    }
    require(!w.sheets.empty(), "No bow sheet at reported spot");
    ++f.car.placement;
    f.t += 1./60.;
    w.advance(f,road);
    require(w.sheets.empty() && w.steps.size()==1 && w.steps.front().water.x==1.f, "Wake crossed recovery");
    f.t -= .1;
    w.advance(f,road);
    require(w.sheets.empty() && w.steps.front().water.x==1.f, "Wake crossed rewind");
    f.live = false;
    w.advance(f,road);
    require(!w.valid && w.steps.empty(), "Water retained outside play");
    cerr << "Wake test passed" << endl;
}
