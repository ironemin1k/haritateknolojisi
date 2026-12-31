#pragma once
#include "game.h"
#include "season.h"
namespace coast {
// The movie was authored at 18:36. Keep it independent from the player clock.
struct Conditions {
    static constexpr double evening = 18.6;
    double hour = evening;
    int rate = 1, sky = 0, lamps = 0;
    double rain = 0, water = 0;
    Season season;
    bool flashes = true;
    WeatherField field;
    struct Storm {
        double remaining = 11., age = 100.;
        unsigned sequence = 0;
        V origin{};
        bool pending = false, arrival = false;
        void advance(double dt, double rain, V position, const WeatherField& weather);
        double light() const {
            return age < .54 ? smooth(0., .055, age) * exp(-6.8 * age) * smooth(.54, .32, age) : 0.;
        }
    } storm;
    // Keep the original weather indices compatible with existing profiles.
    double snowfall = 0., snowpack = 0.;
    // Lasting snow begins at this height. Storms bring it down the slopes, the sun drives it back up.
    double snowLine = 1860.;
    static constexpr int snowSky = 4, weatherCount = 5;
    const wchar_t* weatherName() const { return array{L"Değişken", L"Açık", L"Sisli", L"Yağmurlu", L"Karlı"}[sky]; }
    // Angle of the sun from noon. A quarter turn is sunset.
    double arc() const { return (hour - 13.) * pi / 14. * season.haste(); }
    double sunshine() const { return max(0., cos((hour - 14.) * pi / 12.)) * (1. - rain); }
    // Degrees at the shore. A snowfall brings its own cold air, and a white landscape keeps it.
    double shoreTemperature() const {
        const double open = season.night() + season.swing() * sunshine();
        return mix(mix(open, min(open, 3.), snowpack), min(open, -1.5), snowfall);
    }
    double temperature(double y) const { return shoreTemperature() - Season::lapse * max(0., y); }
    // How deep the ground is buried at a height, and how much of the rain arrives as flakes.
    double cover(double y) const { return max(snowpack, smooth(snowLine - 110., snowLine + 170., y)); }
    double flakes(double y) const { return smooth(1.7, -.3, temperature(y)); }
    void choose(int s) {
        season.pick(s);
        snowLine = season.snowLine();
    }
    void advance(double dt, V position = V(0.)) {
        constexpr double duration[] = {0, 36, 8};
        if (rate) {
            const double hours = dt * (24. / (60. * duration[rate]));
            hour = fmod(hour + hours, 24.);
            season.advance(hours);
        }
        field.advance(dt, sky, hour, position.x, position.z, rain, water);
        const double before = snowfall;
        snowfall = mix(sky == snowSky ? 1. : 0., before, exp(-dt / (sky == snowSky ? 2.3 : 1.4)));
        if (sky != snowSky && snowfall < .0001) snowfall = 0.;
        const double flux = .5 * (before + snowfall);
        const double freeze = .076 * flux;
        const double thaw = (.013 + .021 * smooth(0., .7, cos(arc())) + .059 * rain) * (1. - flux);
        const double oldPack = snowpack;
        snowpack = mix(freeze / (freeze + thaw), snowpack, exp(-dt * (freeze + thaw)));
        if (!snowfall && snowpack < .001) snowpack = 0.;
        if (oldPack > snowpack) {
            const double melt = (oldPack - snowpack) * 1.28;
            water = clip(water + melt);
            if (field.active) {
                for (auto& cell : field.cells) cell[1] = clip(cell[1] + melt);
                water = field.at(position.x, position.z)[1];
            }
        }
        drift(dt);
        storm.advance(dt, rain, position, field);
    }
    void drift(double dt) {
        const double falling = max(rain, snowfall), rest = season.snowLine();
        // Below 90 m the salt air wins. The low roads are buried by the snowpack alone.
        const double settle = max(sky == snowSky ? 320. : 90., shoreTemperature() / Season::lapse - 60.);
        if (falling > .05 && settle < min(rest, snowLine))
            snowLine = mix(settle, snowLine, exp(-dt * .045 * falling));
        else
            snowLine = mix(rest, snowLine, exp(-dt * (.0035 + .009 * sunshine()) * (1. - falling)));
    }
    double fog() const {
        if (sky == snowSky) return .64 * snowfall + .12 * rain;
        if (sky == 3)
            return .48 * rain;
        if (sky == 1)
            return 0;
        if (sky == 2)
            return .86;
        return max(.48 * rain, .52 * smooth(3.7, 6.1, hour) * smooth(9.4, 6.3, hour));
    }
    wstring time() const {
        auto two = [](int n) { return (n < 10 ? L"0" : L"") + to_wstring(n); };
        int minutes = int(hour * 60.) % 1440;
        return two(minutes / 60) + L":" + two(minutes % 60);
    }
};
struct SkyLight {
    glm::vec4 sun, suncol, zen, hor, glow, skyamb, gndamb, phase;
    glm::mat4 carInv;
    glm::vec4 lamps[12]{};
    glm::vec4 weather{}, airflow{};
    glm::vec4 strip[17]{}, tangent[17]{};
    glm::vec4 grid{}, bolt{};
    glm::vec4 cells[WeatherField::rows * WeatherField::columns]{};
    glm::vec4 headlights[5]{}, axes[5]{};
    glm::vec4 chassis[8]{}, heading[8]{};
    glm::vec4 winter{}; // falling snow, accumulated snow, tunnel entry and exit
    glm::vec4 season{}; // blossom, autumn colour, bare boughs, dormant grass
    glm::vec4 climate{1e6f, 20.f, 1e6f, 0.f}; // snow line, degrees at the shore, ice line, flakes in the rain at the eye
    glm::vec4 air[4]{}; // Wind::pack
};
static_assert(sizeof(SkyLight) == 203 * 16);
struct Daylight {
    struct District {
        V low{}, high{};
        M view{1}, proj{1};
        void align(V sun);
    } areas[2], coast;
    V direction{}, shadowDirection{};
    array<glm::vec4, 4> air{};
    int id = 0;
    // The second of two players looks at the shadows laid out for the first.
    bool lent = false;
    V lender{0.};
    explicit Daylight(const Assets& a);
    SkyLight update(Renderer& gpu, const Conditions& time, const Car& c, const V& eye, double tunnel, bool live,
                    double seconds = 0, const Road* road = nullptr, const Farm* damage = nullptr,
                    const Traffic* traffic = nullptr);
    bool refresh();
};
} // namespace coast
