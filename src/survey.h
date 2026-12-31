#pragma once
// Heights and water of the whole region at 4 m for tools/karta/atlas.py:
//   Maestral.exe --heights file
static void takeHeights(const Road& road, const string& file) {
    constexpr int w = 5120, h = 4096;
    vector<float> v(size_t(w) * h * 2);
    vector<thread> crew;
    atomic_int row = 0;
    for (int t = 0; t < 8; ++t)
        crew.emplace_back([&] {
            for (int j; (j = row++) < h;)
                for (int i = 0; i < w; ++i) {
                    const double x = -10240. + i * 4., z = -8192. + j * 4.;
                    auto* o = &v[(size_t(j) * w + i) * 2];
                    o[0] = float(road.world.height(x, z)), o[1] = float(road.world.wild.water(x, z));
                }
        });
    for (auto& t : crew) t.join();
    ofstream(file, ios::binary).write(reinterpret_cast<const char*>(v.data()), v.size() * 4);
}
