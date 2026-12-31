#include "daylight.h"
namespace coast {
WeatherField::Cell WeatherField::at(double x, double z) const {
    double u = clip((x - x0) / spacing, 0., columns - 1.);
    double v = clip((z - z0) / spacing, 0., rows - 1.);
    int i = min(int(u), columns - 2), j = min(int(v), rows - 2);
    const auto* row = cells.data() + j * columns + i;
    Cell sample{};
    for (int k = 0; k < 2; ++k)
        sample[k] = mix(mix(row[0][k], row[1][k], u - i),
                        mix(row[columns][k], row[columns + 1][k], u - i), v - j);
    return sample;
}

void WeatherField::advance(double dt, int sky, double hour, double x, double z, double& rain, double& water) {
    auto integrate = [dt, sky](double target, double& r, double& w) {
        const double a = r;
        r = mix(target, a, exp(-dt / (target > a ? 1.45 : 1.05)));
        if (r < .0001 && target == 0.) r = 0.;
        const double mean = .5 * (a + r);
        // Fine drops darken the binder but contribute little standing water.
        // Integrate competing fill and drainage even after the front moves.
        // This keeps local history continuous across render frame rates.
        const double fill = .042 * mean * (.15 + .85 * mean);
        const double drain = (sky == 1 ? .021 : .014) * (1. - mean);
        w = mix(fill / (fill + drain), w, exp(-dt * (fill + drain)));
        if (!r && w < .001) w = 0.;
    };
    const bool moving = sky == 0 && hour > 12. && hour < 17.;
    if (!active && !moving) {
        integrate(sky == 3 ? 1. : 0., rain, water);
        return;
    }
    if (!active) cells.fill({rain, water});
    active = false;
    for (int j = 0; j < rows; ++j) {
        for (int i = 0; i < columns; ++i) {
            auto& cell = cells[i + j * columns];
            double target = sky == 3 ? 1. : 0.;
            if (moving) {
                // The front crosses the pass first and reaches the coast later.
                double X = x0 + spacing * i, Z = z0 + spacing * j;
                double advance = -Z * .00057 + .21 * sin(X * .0017 + Z * .0007) + X * .000063;
                double local = hour + advance;
                target = smooth(14.1, 14.55, local) * smooth(16.05, 15.4, local);
            }
            integrate(target, cell[0], cell[1]);
            active |= cell != cells[0];
        }
    }
    auto local = at(x, z);
    rain = local[0];
    water = local[1];
}

void Conditions::Storm::advance(double dt, double rain, V position, const WeatherField& weather) {
    arrival = false;
    age += dt;
    if (pending && age * 343. >= length(position - origin)) {
        pending = false;
        arrival = true;
    }
    if (rain < .3) {
        remaining = 11.;
        return;
    }
    remaining -= dt * smooth(.73, .97, rain);
    if (remaining > 0. || pending) return;
    // Keep the discharge over the wet side of the front. A fixed source
    // lets the listener drive towards or away from the pressure wave.
    ++sequence;
    double angle = sequence * 2.39996323;
    double distance = 640. + 920. * (.5 + .5 * cos(sequence * 4.1));
    V offset(cos(angle) * distance, 310., sin(angle) * distance);
    origin = position + offset;
    if (weather.active && weather.at(origin.x, origin.z)[0] < .52)
        origin = position + V(-offset.x, offset.y, -offset.z);
    remaining = 23. + 8. * sin(sequence * 1.74);
    age = 0.;
    pending = true;
}
}
