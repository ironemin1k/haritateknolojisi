#pragma once
// Just enough of the game for src/relief.cpp to stand alone: check_relief.py builds it beside these two headers, without window or graphics card.
#include <algorithm>
#include <array>
#include <cmath>
#include <cstdint>
#include <filesystem>
#include <fstream>
#include <iterator>
#include <memory>
#include <stdexcept>
#include <string>
#include <unordered_map>
#include <vector>
#define GLM_ENABLE_EXPERIMENTAL
#include <glm/glm.hpp>
#include <nlohmann/json.hpp>
namespace coast {
using namespace std;
using Json = nlohmann::json;
struct MappedFile {
    vector<char> bytes;
    const char* data = nullptr;
    size_t size = 0;
    explicit MappedFile(const filesystem::path& path) {
        ifstream f(path, ios::binary | ios::ate);
        if (!f) throw runtime_error("Missing " + path.string());
        bytes.resize(size_t(f.tellg())), f.seekg(0), f.read(bytes.data(), streamsize(bytes.size())), data = bytes.data(), size = bytes.size();
    }
};
struct WildGround {
    double x0 = 0, z0 = 0, step = 2;
    int w = 0, h = 0;
    const uint16_t* heights = nullptr;
    const float* ranges = nullptr;
    double at(int i, int j) const {
        const float* r = ranges + 2 * ((j >> 6) * ((w + 63) >> 6) + (i >> 6));
        return double(r[0]) + heights[size_t(j) * w + i] * double(r[1]);
    }
    double height(double x, double z) const {
        const double u = (x - x0) / step, v = (z - z0) / step;
        const int i = clamp(int(floor(u)), 0, w - 2), j = clamp(int(floor(v)), 0, h - 2);
        const double a = u - i, b = v - j;
        return a + b < 1. ? at(i, j) * (1. - a - b) + at(i + 1, j) * a + at(i, j + 1) * b
                          : at(i + 1, j + 1) * (a + b - 1.) + at(i + 1, j) * (1. - b) + at(i, j + 1) * (1. - a);
    }
};
struct WildSurvey {
    WildGround ground;
    shared_ptr<MappedFile> file;
};
} // namespace coast
