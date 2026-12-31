#include "acoustics.h"
namespace coast {
AcousticPath AcousticPath::trace(const Road& road, const Farm& damage, V ear, V right,
                                 V source, V relativeVelocity, bool tunnel) {
    AcousticPath result;
    V ray = source - ear;
    result.distance = length(ray);
    if (result.distance < .01) return result;
    V direction = ray / result.distance;
    result.pan = clip(dot(direction, right), -.94, .94);
    double radial = dot(direction, relativeVelocity);
    result.pitch = 343. / (343. + clip(radial, -90., 90.));
    if (result.distance > 92.) {
        result.direct = 0.;
        return result;
    }
    double obstruction = 0.;
    if (result.distance > 2.) {
        // Partial occlusion at a facade edge. Use surviving panels of a
        // damaged house and let sound pass through an opened bay.
        for (double lateral : {-.68, 0., .68})
            if (road.wallClearance(ear, ray + right * lateral, nullptr, &damage) < .999)
                obstruction += .31;
        if (!tunnel && obstruction < .9) {
            int steps = min(12, int(result.distance / 3.));
            for (int i = 1; i < steps; ++i) {
                V p = ear + ray * (double(i) / steps);
                double height = road.world.height(p.x, p.z);
                obstruction = max(obstruction, .84 * smooth(.05, 1.65, height - p.y));
            }
        }
    }
    result.direct = (1. - .81 * obstruction) * smooth(92., 24., result.distance);
    // The cut-off changes with obstruction as well as level. Distant
    // sources behind buildings retain mostly the low-frequency component.
    double hz = mix(16000., 390., obstruction) / (1. + .012 * result.distance);
    result.filter = 1. - exp(-2. * pi * hz / 48000.);
    return result;
}

Enclosure Enclosure::probe(const Road& road, const Farm& damage, V ear, V right, double tunnel) {
    Enclosure room;
    V forward = cross(V(0,1,0), right);
    auto wall = [&](double side, double& delay) {
        double distance = 27.;
        for (double lean : {-.52, 0., .52}) {
            V ray = normalize(right * side + forward * lean) * 27.;
            distance = min(distance, 27. * road.wallClearance(ear, ray, nullptr, &damage));
        }
        // First-order image path to a wall and back. Stagger the tunnel
        // taps to avoid identical returns at both ears.
        double d = mix(distance, 4.45 + side * .51, tunnel);
        delay = clip(2. * d * 48000. / 343., 86., 7900.);
        return mix(.28 * smooth(27., 1., distance), .32, tunnel);
    };
    room.left = wall(-1., room.delayL);
    room.right = wall(1., room.delayR);
    room.decay = mix(.41 * smooth(.015, .47, room.left + room.right), .77, tunnel);
    return room;
}

void Reflections::clear() {
    fill(early.begin(), early.end(), 0.f);
    fill(diffuse.begin(), diffuse.end(), array<float,4>{});
    low = {};
    current = {};
    cursor = 0;
}
void Reflections::process(double& left, double& right, const Enclosure& room) {
    // Continuously variable fractional taps, then four mutually prime
    // delay lengths coupled by a normalized Hadamard matrix.
    auto& s = current;
    s.left += (room.left - s.left) * .00074;
    s.right += (room.right - s.right) * .00074;
    s.decay += (room.decay - s.decay) * .0005;
    auto tap = [&](double& delay, double target, double gain) {
        delay += clip((target - delay) * .00044, -.26, .26);
        int n = int(delay), i = (cursor - n) & (frames - 1);
        return gain * mix(early[i], early[(i - 1) & (frames - 1)], delay - n);
    };
    double mono = .5 * (left + right);
    early[cursor] = float(mono);
    double a = tap(s.delayL, room.delayL, s.left), b = tap(s.delayR, room.delayR, s.right);
    constexpr int delays[]{1493, 1867, 2131, 2617};
    for (int k = 0; k < 4; ++k) {
        double v = diffuse[(cursor - delays[k]) & 4095][k];
        low[k] += (v - low[k]) * .48;
        if (abs(low[k]) < 1e-16) low[k] = 0.;
    }
    double sum = low[0] + low[1], diff = low[0] - low[1];
    double pair = low[2] + low[3], split = low[2] - low[3];
    double send = mono * (s.left + s.right) * .20, gain = .5 * s.decay;
    diffuse[cursor & 4095] = {float(send + gain * (sum + pair)), float(send + gain * (diff + split)),
                              float(-send + gain * (sum - pair)), float(send + gain * (diff - split))};
    left += .77 * a + .14 * b + .64 * (low[0] + low[2]);
    right += .77 * b + .14 * a + .64 * (low[1] - low[3]);
    cursor = (cursor + 1) & (frames - 1);
}
}
