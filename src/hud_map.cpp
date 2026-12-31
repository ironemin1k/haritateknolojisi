// The map and the route.
#include "hud_parts.h"
namespace coast {
using namespace Gdiplus;

void HUD::drawMap(Graphics&, bool) const {}

void HUD::drawRoute(Graphics& g) const {
    const auto& j = *trip;
    if (j.prefs.map && !touch)
        drawMap(g, false);
    if (car.protection > 0 || car.stuckTime > 1.35) {
        bool active = car.protection > 0;
        float progress =
            float(active ? car.protection / Driver::protectionSeconds : clip((car.stuckTime - 1.35) / 2.15));
        pill(g, 487, 609, 306, 44, Color(210, 9, 24, 32), false, 8);
        textAt(g, active ? L"Geçici çarpışma koruması" : L"Araç sıkıştı    ·    R   Kurtar", 640, 628, 15,
               active ? mint : gold, FontStyleBold);
        rectangle(g, 502, 643, 276, 3, Color(80, 220, 239, 240));
        rectangle(g, 502, 643, 276 * progress, 3, active ? mint : gold);
    }
    auto tag = [&](float x, float y, float w, const wstring& a, const wstring& b, Color accent) {
        pill(g, x, y, w, 66, Color(208, 12, 27, 34), false, 8);
        rectangle(g, x, y + 9, 3, 48, accent);
        label(g, a, x + 15, y + 20, 14, accent, true);
        label(g, b, x + 15, y + 44, 19, cream, true);
    };
    if (!touch) {
        if (j.prefs.map) {
            pill(g, 81, 467, 76, 27, Color(189, 8, 18, 24), false, 7);
            textAt(g, j.clock.time(), 119, 480, 15, cream, FontStyleBold);
        }
        if (traffic->buddy >= 0) {
            const auto& buddy = traffic->cars[traffic->buddy];
            pill(g, 1040, 27, 209, 40, Color(202, 12, 27, 34), false, 6);
            double distance = j.road.route(buddy.s, j.road.navigation(car).s).distance;
            textAt(g, L"Konvoy   /   Luka   " + metres(distance), 1144, 47, 15, mint, FontStyleBold);
        }
        if (j.writeError)
            tag(32, 30, 300, L"KAYIT YAZILAMADI", L"Diskte yer olduğundan emin ol", gold);
        else if (bench && bench->active()) {
            // The braking instrument takes the route card's position.
        } else if (j.noticeTime > 0)
            tag(32, 30, 304, j.subtitle, j.title, mint);
        else if (j.target >= 0) {
            const auto& dest = j.places[j.target];
            const auto plan = j.road.route(car.s, dest.s);
            const double face = cos(car.h) * j.road.at(car.s).hx + sin(car.h) * j.road.at(car.s).hz;
            const bool reverse = plan.count && (plan.legs[0].to - car.s) * face < -13;
            tag(32, 30, 285, metres(plan.distance) + L"   •   " + (reverse ? L"U dönüşü" : j.road.ways[j.road.indexOf(car.s)].label), dest.name, gold);
        }
        if (j.prefs.driftMode && !rear) {
            pill(g, 1121, 535, 90, 24, Color(211, 8, 23, 29), false, 6);
            textAt(g, L"DRİFT", 1166, 546, 13, gold, FontStyleBoldItalic);
        }
        const auto& d = j.drift;
        if ((d.score >= 12 || d.feedback > 0) && j.stage != Journey::Grid) {
            using Run = Journey::DriftRun;
            bool live = d.score > 0, lost = d.outcome == Run::Impact || d.outcome == Run::Spin;
            Color tone = lost ? Color(255, 138, 102) : live ? gold : mint;
            float y = hints || done || car.s < 21 ? 72.f : 28.f;
            wstring title = live                       ? (d.links ? L"BAĞLANTI  " + to_wstring(d.links) : L"DRİFT")
                            : d.outcome == Run::Impact ? L"TEMAS"
                            : d.outcome == Run::Spin   ? L"SPİN"
                            : d.outcome == Run::Record ? L"YENİ REKOR"
                                                       : L"DRİFT";
            int degrees = int(round((live ? abs(car.slip) : d.peak) * 180 / pi));
            int factor = int(d.multiplier() * 10 + .5);
            pill(g, 492, y, 296, 70, Color(215, 8, 23, 29), false, 9);
            label(g, title, 510, y + 17, 13, tone, true);
            label(g, (lost ? L"−" : L"") + to_wstring(live ? int(d.score) : d.result), 509, y + 43, 28, cream,
                  true);
            if (lost)
                label(g, L"Seri sona erdi", 771, y + 35, 16, tone, true, true);
            else {
                label(g, L"×" + to_wstring(factor / 10) + L"," + to_wstring(factor % 10), 771, y + 19, 21, tone,
                      true, true);
                label(g, to_wstring(int(d.distance)) + L" m     " + to_wstring(degrees) + L"°", 771, y + 45, 16,
                      cream, true, true);
            }
            float timer =
                live ? float(clip(d.grace / Run::linkWindow)) : float(clip(d.feedback / (lost ? 1.25 : 2.)));
            rectangle(g, 510, y + 61, 260, 3, Color(75, 192, 205, 216));
            rectangle(g, 510, y + 61, 260 * timer, 3, tone);
        }
        static constexpr const wchar_t* terrain[] = {L"",          L"ÇAKIL", L"TOPRAK", L"ÇİM",  L"KURU PLAJ",
                                                     L"ISLAK PLAJ", L"ÇAMUR", L"SIĞ SU", L"AHŞAP", L"KAR"};
        static_assert(std::size(terrain) == WheelContact::Snow + 1);
        int contacts[std::size(terrain)]{};
        int material = WheelContact::Asphalt;
        for (const auto& tyre : car.patch) {
            ++contacts[tyre.material];
            if (contacts[tyre.material] >= contacts[material])
                material = tyre.material;
        }
        if (contacts[WheelContact::Water])
            material = WheelContact::Water;
        textAt(g,
               (bench && bench->active())
                   ? (padHints ? L"Sol   Tekrar     Aşağı   Çık" : L"V   Tekrar     T   Çık")
               : rear                                              ? L"GERİ BAKIŞ"
               : material && !car.ride.airborne()                  ? terrain[material]
                                                                   : L"J   /   GEZİ GÜNLÜĞÜ",
               119, 696, 12, cream, FontStyleBold, false, true);
    }
}

} // namespace coast
