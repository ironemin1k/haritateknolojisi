#pragma once
#include "game.h"
namespace coast {
// The turning year. Everything that grows, freezes or thaws reads these curves,
// so the woods, the tyres and the lakes always agree on the time of year.
class Season {
  public:
    enum Choice { Spring, Summer, Autumn, Winter, Calendar, Count };
    static constexpr double days = 3.; // simulated days in each season while the calendar runs
    static constexpr double lapse = .0065; // degrees lost with every metre climbed
    int choice = Summer;
    double year = 1.5; // whole numbers open a season, four of them make a year
    Season() = default;
    explicit Season(int c) { pick(c); }
    void pick(int c) {
        choice = clamp(c, 0, Count - 1);
        if (choice != Calendar) year = double(choice) + .5;
    }
    void advance(double hours) {
        if (choice == Calendar) year = fmod(year + hours / (24. * days), 4.);
    }
    int current() const { return int(year) & 3; }
    const wchar_t* name() const { return array{L"İlkbahar", L"Yaz", L"Sonbahar", L"Kış"}[current()]; }
    wstring label() const { return choice == Calendar ? wstring(L"Takvim: ") + name() : wstring(name()); }

    double bloom() const { return blend({1., 0., 0., 0.}); }
    double colour() const { return blend({0., 0., 1., .5}); }
    double bare() const { return blend({.10, 0., .16, .97}); }
    double dormant() const { return blend({0., 0., .22, .9}); }
    // Leaves lie on the forest floor until spring grows over them.
    double litter() const { return blend({0., 0., 1., 1.}); }
    double night() const { return blend({8., 19., 13., 1.5}); }  // degrees at the shore
    double swing() const { return blend({10., 14., 13., 8.}); }  // gained by a sunny afternoon
    double snowLine() const { return blend({1380., 2600., 1860., 480.}); }
    // Reach of the old snowfields in the high gullies.
    double lasting() const { return blend({.95, .10, .30, 1.4}); }
    // Water above this height carries ice.
    double iceLine() const { return blend({1450., 4000., 2600., 440.}); }
    // How far the sun climbs above its place in the golden hour, and how much quicker it runs in winter.
    double climb() const { return blend({.46, 1., .34, .04}); }
    double haste() const { return blend({1., 1., 1., 1.2}); }
    // Meltwater keeps the torrents full in spring.
    double flow() const { return blend({.52, 0., 0., .10}); }

  private:
    double blend(const array<double, 4>& keys) const {
        // Hold the character of a season through its middle, change across its borders.
        const double f = year < .5 ? year + 3.5 : year - .5;
        const int i = int(f) & 3;
        return mix(keys[i], keys[(i + 1) & 3], smooth(.16, .84, f - floor(f)));
    }
};
}
