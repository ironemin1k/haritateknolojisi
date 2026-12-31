#pragma once
#include <cmath>
#include <string>

namespace coast {
// Local road-edge profiles. A two metre height cell straddles the lower
// carriageway and a retaining wall here. Moving any of its four corners
// would pull the upper road into the lower one, or lift the tunnel portal.
// Cubics use metres along the edge tangent. See tools/karta/check_shelves.py.
struct RoadShelf {
    double x, z, tx, tz, side;
    double curve[4], height[4], bank[4];
    double run, apron, blend, sense; // +1 fill, -1 cut
    static double value(const double* c, double s) {
        return ((c[3] * s + c[2]) * s + c[1]) * s + c[0];
    }
    static double fade(double d, double a, double b) {
        if (d <= a) return 1.;
        if (d >= b) return 0.;
        const double t = (d - a) / (b - a);
        return 1. - t * t * (3. - 2. * t);
    }
    double ground(double px, double pz, double y) const {
        const double dx = px - x, dz = pz - z;
        if (std::abs(dx) > 15. || std::abs(dz) > 15.) return y;
        const double s = tx * dx + tz * dz;
        if (std::abs(s) >= run) return y;
        const double d = side * (tx * dz - tz * dx) - value(curve, s);
        if (d >= blend || d <= -2.6) return y;
        const double top = value(height, s) + d * value(bank, s) - sense * .012;
        if (sense * (top - y) <= 0.) return y;
        return y + (top - y) * fade(std::abs(s), run - 2., run) * fade(-d, 1.4, 2.6) * fade(d, apron, blend);
    }
};

// Tangents and fits are calculated from the packed, banked road edges.
// Keep both levels of the Kanjon cut and the D8F portal separate.
// The centreline, racing line and station heights stay put.
inline constexpr RoadShelf shelves[] = {
    {4572.149574, 2881.550459, -.96067170, .27768665, -1.,
        {.00046507, .00018154, -.01187473, .00018047},
        {64.7594722, -.0873152861, .00550081474, .00001135758},
        {-.02971777, .001312195, .000113663, -.0000009}, 10.65, .38, .85, -1.},
    {9117.419547, 7593.929009, .13417630, .99095748, 1.,
        {-.0003399, .000468975, -.004271737, -.0000632439},
        {48.94956, .06789148, -.000074895, .000002805},
        {-.02322885, -.000992785, -.000000993, .000000699}, 9.9, 1.09, 1.51, 1.},
    {4573.85230338, 2882.58293023, .95108768, -.30892108, -1.,
        {-.00638744370, .00041876627, -.00497564294, -.00005157960},
        {67.98539474216, .06886955954, -.00003112073, .00000388801},
        {-.02662471406, -.00068641880, .00000211126, .00000057225}, 12.8, .25, .72, 1.}
};

// Emit the same coefficients into the terrain shader for all render passes.
inline std::string shelfShader() {
    auto number = [](double v) { return std::to_string(v); };
    auto cubic = [&](const double* q) {
        std::string out = "vec4f(";
        for (int i = 0; i < 4; ++i) out += number(q[i] * 100000.) + (i == 3 ? ") * .00001" : ",");
        return out;
    };
    std::string out = "fn roadBench(p:vec2f, bed:f32) -> f32 { var h=bed;\n";
    for (const auto& a : shelves) {
        out += "{let v=p-vec2f(" + number(a.x) + "," + number(a.z) + "); if(all(abs(v)<vec2f(15.))){";
        out += "let t=vec2f(" + number(a.tx) + "," + number(a.tz) + ");let s=dot(v,t);";
        out += "let basis=vec4f(1.,s,s*s,s*s*s);let d=" + number(a.side) + "*dot(v,vec2f(-t.y,t.x))-dot(basis," + cubic(a.curve) + ");";
        out += "let sense=" + number(a.sense) + "; let grade=dot(basis," + cubic(a.height) + ")+d*dot(basis," + cubic(a.bank) + ")-sense*.012;";
        out += "let factor=(1.-smoothstep(" + number(a.run-2.) + "," + number(a.run) + ",abs(s)))*(1.-smoothstep(1.4,2.6,-d))";
        out += "*(1.-smoothstep(" + number(a.apron) + "," + number(a.blend) + ",d));";
        out += "h+=sense*max(0.,sense*(grade-h))*factor;}}\n";
    }
    return out + "return h;}\n";
}
} // namespace coast
