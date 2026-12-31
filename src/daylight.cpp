#include "daylight.h"
#include <algorithm>
namespace coast {
Daylight::Daylight(const Assets& a) {
    auto& db = a.db;
    id = db.at("lighting");
    for (auto& area : areas) area.low = V(-690., 0., -690.), area.high = V(690., 300., 690.);
    coast = areas[1];
}
// Keep the full town and coast within their respective light frusta at any hour.
void Daylight::District::align(V sun) {
    V center = .5 * (low + high);
    view = glm::lookAt(center + sun * 1600., center, V(0, 1, 0));
    V a(1e6), b(-1e6);
    for (int i = 0; i < 8; i++) {
        V point(view * glm::dvec4(i & 1 ? high.x : low.x, i & 2 ? high.y : low.y, i & 4 ? high.z : low.z, 1));
        a = glm::min(a, point);
        b = glm::max(b, point);
    }
    proj = glm::orthoRH_ZO(a.x, b.x, a.y, b.y, max(1., -b.z - 60.), -a.z + 60.);
}
bool Daylight::refresh() {
    // Reuse the two large static maps while the sun has moved by < 0.25 degrees.
    if (dot(direction, shadowDirection) > cos(.25 * pi / 180))
        return false;
    shadowDirection = direction;
    for (auto& area : areas)
        area.align(direction);
    return true;
}
SkyLight Daylight::update(Renderer& gpu, const Conditions& clock, const Car& c, const V& eye, double tunnel,
                          bool live, double seconds, const Road* road, const Farm* damage, const Traffic* traffic) {
    SkyLight l{};
    // Reuse the inland shadow atlas while travelling beyond the pass.
    // Snap the centre so the map can be reused between sectors.
    auto& region = areas[1];
    V centre = (region.low + region.high) * .5;
    const V seat = lent ? lender : eye;
    if (road) {
        if (abs(seat.x-centre.x) > 260. || abs(seat.z-centre.z) > 260.) {
            V anchor(round(seat.x/320.)*320.,163.,round(seat.z/320.)*320.);
            region.low = anchor - V(690.,163.,690.);
            region.high = anchor + V(690.,241.,690.);
            if (road) {
                // The high mountains rise far above the valley's own box.
                const auto& land = road->world.wild.ground;
                for (double z = region.low.z; z <= region.high.z; z += 46.)
                    for (double x = region.low.x; x <= region.high.x; x += 46.)
                        if (land.covers(x, z)) region.high.y = max(region.high.y, land.height(x, z) + 45.);
                double floor = 1e9;
                for (double z = region.low.z; z <= region.high.z; z += 92.)
                    for (double x = region.low.x; x <= region.high.x; x += 92.)
                        floor = min(floor, land.covers(x, z) ? land.height(x, z) : 22.);
                region.low.y = max(region.low.y, floor - 20.);
            }
            shadowDirection = V(0.);
        }
    }
    if (live && clock.water > .001 && road) {
        // Centreline and banking for the wet reflection pass. Keep the
        // scene distance channel intact for glass, motion blur and fog.
        for (int i = 0; i < 17; i++) {
            double station = road->bounded(c.s + 6. * (i - 8));
            auto a = road->at(station);
            l.strip[i] = glm::vec4(a.x, a.y + .04, a.z, station);
            l.tangent[i] = glm::vec4(a.hx, a.hz, a.bank, a.hw);
        }
    }
    const double h = clock.hour;
    const double arc = clock.arc();
    const double height = cos(arc);
    const double dark = smooth(.16, -.14, height);
    const double day = smooth(.31, .83, height);
    const double fog = clock.fog();
    const double haze = max({day, dark, smooth(.307, 0., height) * .72, fog});
    // At 18:36 this direction coincides with the original shadow map exactly.
    const double rise = .262 * max(.014, height) / cos(.4 * pi);
    V direct(-.875 * sin(arc) / sin(.4 * pi), rise > .262 ? mix(.262, rise, clock.season.climb()) : rise, .408);
    const double nightArc = (h < 12 ? h + 24 : h) - 25.;
    const V moon(-.78 * cos(nightArc * .29), .48 + .22 * cos(nightArc * .56), .47 + .64 * sin(nightArc * .26));
    direction = normalize(glm::mix(normalize(direct), normalize(moon), smooth(.012, -.15, height)));
    const double rain = live ? clock.rain : 0.;
    double beam =
        live ? (clock.lamps == 0 ? max({dark, tunnel, fog * .76, rain * .86}) : double(clock.lamps == 1)) : 0;
    l.weather = glm::vec4(rain, clock.water, seconds, abs(c.v));
    if (live && road) {
        const auto bore = road->nearestTunnel(c.s);
        l.winter = glm::vec4(clock.snowfall, clock.snowpack, bore.from, bore.to);
    }
    if (live) {
        const auto& year = clock.season;
        l.season = glm::vec4(year.bloom(), year.colour(), year.bare(), year.dormant());
        l.climate = glm::vec4(clock.snowLine, clock.shoreTemperature(), year.iceLine(), clock.flakes(eye.y));
    }
    if (live && clock.field.active) {
        l.grid = glm::vec4(WeatherField::x0, WeatherField::z0, 1. / WeatherField::spacing, 1.);
        for (size_t i = 0; i < clock.field.cells.size(); ++i) {
            const auto& cell = clock.field.cells[i];
            l.cells[i] = glm::vec4(cell[0], cell[1], 0., 0.);
        }
    }
    l.airflow = glm::vec4(c.dist, c.wiper, c.sferza ? 1. : 0., 1. - tunnel);
    for (int i = 0; i < 4; ++i) l.air[i] = air[i];
    l.sun = glm::vec4(direction, h); // Local time for the four clock faces in Borgo Alto.
    l.phase = glm::vec4(dark, haze, fog, beam);
    auto color = [&](V sunset, V noon, V midnight) {
        V out = glm::mix(glm::mix(sunset, noon, day), midnight, dark);
        return glm::vec4(out, 0.);
    };
    const double sunPower = smooth(.01, .28, height);
    V sunCol = glm::mix(V(5.6, 3.72, 2.05), V(3.94, 3.85, 3.63), day) * sunPower;
    l.suncol = glm::vec4((sunCol + V(.044, .064, .106) * dark) * (1. - .91 * fog), 0.);
    l.zen = color({.10, .20, .36}, {.045, .235, .60}, {.006, .014, .045});
    l.hor = color({.60, .47, .38}, {.55, .77, .98}, {.036, .064, .127});
    l.glow = color({1.50, .80, .34}, {.90, .94, 1.04}, {.065, .082, .13});
    l.skyamb = color({.36, .42, .56}, {.49, .62, .80}, {.034, .052, .104});
    l.gndamb = color({.36, .25, .165}, {.40, .35, .32}, {.044, .032, .025});
    l.hor = glm::mix(l.hor, glm::vec4(.51, .59, .64, 0) * float(1. - .91 * dark), float(fog));
    if (rain > 0) {
        float w = float(rain), light = float(1. - .9 * dark);
        // Under a rain deck next to nothing of the sun itself is left, so nothing throws a hard shadow.
        l.suncol *= 1.f - .975f * w;
        l.glow *= 1.f - .93f * w;
        l.zen = glm::mix(l.zen, glm::vec4(.095, .127, .169, 0) * light, w);
        l.hor = glm::mix(l.hor, glm::vec4(.33, .395, .46, 0) * light, w);
        l.skyamb = glm::mix(l.skyamb, glm::vec4(.31, .379, .465, 0) * light, w);
        l.gndamb = glm::mix(l.gndamb, glm::vec4(.17, .19, .22, 0) * light, w);
    }
    l.zen.w = float(clock.sky == 1 ? 0. : rain);
    if (live && clock.sky == 0) {
        double basin = smooth(120., 35., eye.y);
        l.phase.z *= float(mix(1., .22+.78*basin, smooth(.05,.44,fog)*(1.-rain)));
    }
    if (live && clock.flashes && clock.storm.light() > 0.) {
        double range = length(clock.storm.origin - eye);
        double pulse = clock.storm.light() * 1.35 / (1. + range * range / 1650000.);
        l.bolt = glm::vec4(clock.storm.origin, pulse);
        const glm::vec4 flash(.55f, .68f, 1.f, 0.f);
        l.skyamb += flash * float(.66 * pulse);
        l.gndamb += flash * float(.25 * pulse);
        l.hor += flash * float(.45 * pulse);
        l.zen += flash * float(.58 * pulse);
    }
    const double white = live ? clock.cover(eye.y) : 0.;
    if (live && (clock.snowfall || white > 0.)) {
        float overcast = float(clock.snowfall), light = float(1.-.91*dark);
        l.zen.w = max(l.zen.w, .75f * overcast);
        l.suncol *= 1.f - .79f * overcast;
        l.glow *= 1.f - .85f * overcast;
        l.hor = glm::mix(l.hor,glm::vec4(.55,.62,.69,0.)*light,overcast);
        l.skyamb = glm::mix(l.skyamb,glm::vec4(.50,.57,.69,0.)*light,overcast);
        l.gndamb = glm::mix(l.gndamb,l.skyamb*.76f,float(white));
    }
    l.carInv = glm::mat4(inverse(c.frame));
    // Independent of headlamps. In daylight the ambient shadow is needed
    // even if no lamp is lit. Order by eye distance and fade the last slot.
    if(traffic) {
        array<double,9> ranges;
        ranges.fill(102.);
        for(const auto& car:traffic->cars) {
            if(!car.visible) continue;
            V base(car.m[3]);
            const double range=length(eye-base);
            if(range>=ranges.back()) continue;
            size_t i=8;
            for(;i>0 && range<ranges[i-1];--i) {
                ranges[i]=ranges[i-1];
                if(i<8) {
                    l.chassis[i]=l.chassis[i-1];
                    l.heading[i]=l.heading[i-1];
                }
            }
            ranges[i]=range;
            if(i==8) continue;
            l.chassis[i]=glm::vec4(base, car.length);
            l.heading[i]=glm::vec4(V(car.m[0]), car.width);
        }
        for(int i=0;i<8;++i) l.heading[i].w*=float(smooth(ranges[8],ranges[8]-17.,ranges[i]));
    }
    if (dark > .001 && road) {
        struct Candidate {
            double d;
            V point;
        };
        vector<Candidate> close;
        for (const auto& lamp : road->world.lamps) {
            V position = lamp.bulb;
            if (dot(position - eye, position - eye) > 147. * 147.)
                continue;
            if (live && damage) {
                auto hit = damage->impacts.find(lamp.owner);
                if (hit != damage->impacts.end()) {
                    const auto& b = hit->second;
                    if (b.broken())
                        continue;
                    const auto& pole = road->world.objects[lamp.owner];
                    V foot = pole.centre - V(0., pole.half.y, 0.);
                    position = foot + glm::angleAxis(b.damage * .34, b.axis) * (position - foot);
                }
            }
            double d = length(position - eye);
            if (d < 145.)
                close.push_back({d, position});
        }
        size_t n = min<size_t>(12, close.size());
        partial_sort(close.begin(), close.begin() + n, close.end(),
                     [](const auto& a, const auto& b) { return a.d < b.d; });
        double cutoff = close.size() > 12 ? close[12].d : 145.;
        if (close.size() > 12)
            for (size_t i = 13; i < close.size(); i++)
                cutoff = min(cutoff, close[i].d);
        for (size_t i = 0; i < n; i++)
            l.lamps[i] = glm::vec4(close[i].point, smooth(cutoff, cutoff - 8., close[i].d));
    }
    if (live && traffic && road) {
        // Keep the five closest contributing beams. The render budget is
        // independent of the number of vehicles simulated on the route.
        int slot = 0;
        array<double,5> distances{};
        for (const auto& vehicle : traffic->cars) {
            if (!vehicle.visible) continue;
            V forward(vehicle.m[0]), up(vehicle.m[1]);
            V source = V(vehicle.m[3]) + forward * vehicle.length + up * (vehicle.kind==2 ? .92 : .65);
            double distance = length(source-eye);
            if (distance >= 118.) continue;
            double localRain = clock.field.active ? clock.field.at(source.x,source.z)[0] : rain;
            double power = max({dark, road->tunnel(vehicle.s,12.), .71*fog, localRain*.86}) * smooth(118.,76.,distance);
            if (power < .005) continue;
            int pos=slot;
            while(pos>0 && distance<distances[pos-1]) --pos;
            if(pos==5) continue;
            for(int j=min(4,slot);j>pos;--j) {
                distances[j]=distances[j-1];
                l.headlights[j]=l.headlights[j-1];
                l.axes[j]=l.axes[j-1];
            }
            distances[pos]=distance;
            l.headlights[pos] = glm::vec4(source, power*(vehicle.kind==2 ? .63 : 1.28));
            l.axes[pos] = glm::vec4(forward,vehicle.kind==2 ? 0. : .55);
            slot=min(5,slot+1);
        }
    }
    gpu.queue.WriteBuffer(gpu.buffers[id], 0, &l, sizeof(l));
    return l;
}
} // namespace coast
